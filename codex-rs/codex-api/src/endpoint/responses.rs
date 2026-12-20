use crate::auth::SharedAuthProvider;
use crate::common::ResponseStream;
use crate::common::ResponsesApiRequest;
use crate::common::with_tool_results;
use crate::endpoint::session::EndpointSession;
use crate::error::ApiError;
use crate::provider::Provider;
use crate::requests::Compression;
use crate::requests::headers::build_session_headers;
use crate::requests::headers::insert_header;
use crate::requests::headers::subagent_header;
use crate::sse::spawn_response_stream;
use crate::telemetry::SseTelemetry;
use codex_client::EncodedJsonBody;
use codex_client::HttpTransport;
use codex_client::RequestCompression;
use codex_client::RequestTelemetry;
use codex_client::TransportError;
use codex_protocol::models::ToolResultBody;
use codex_protocol::protocol::SessionSource;
use http::HeaderMap;
use http::HeaderValue;
use http::Method;
use http::StatusCode;
use serde_json::Value;
use std::sync::Arc;
use std::sync::OnceLock;
use std::time::Duration;
use tokio::time::Instant;
use tracing::instrument;
use uuid::Uuid;

/// One budget shared by the WebOS bridge wait and any explicit capacity refusals.
/// Allow the UI's temporary requests to account for the same wait.
pub const WEBOS_CAPACITY_WAIT: Duration = Duration::from_secs(60);
const WEBOS_MAX_RETRIES: u64 = 9;

fn webos_wait_header(headers: &mut HeaderMap, deadline: Instant) {
    let remaining = deadline.saturating_duration_since(Instant::now());
    let seconds = remaining.as_nanos().div_ceil(1_000_000_000);
    if seconds > 0 {
        insert_header(headers, "x-qcodex-wait-seconds", &seconds.to_string());
    } else {
        headers.remove("x-qcodex-wait-seconds");
    }
}

fn capacity_message(error: &ApiError) -> Option<&'static str> {
    let ApiError::Transport(TransportError::Http {
        status: StatusCode::TOO_MANY_REQUESTS,
        body: Some(body),
        ..
    }) = error
    else {
        return None;
    };
    let failure = serde_json::from_str::<Value>(body).ok()?;
    match failure.pointer("/error/code")?.as_str()? {
        "account_busy" => {
            Some("Your WebOS account has other requests running. Try again when one finishes.")
        }
        "tier_busy" | "capacity_wait_ended" => Some(
            "This WebOS model is still busy. No generation started for this request. Try again later.",
        ),
        _ => None,
    }
}

fn capacity_delay(error: &ApiError, retries: u64) -> Option<Duration> {
    let ApiError::Transport(TransportError::Http {
        status: StatusCode::TOO_MANY_REQUESTS,
        body: Some(body),
        retry_after,
        ..
    }) = error
    else {
        return None;
    };
    let failure = serde_json::from_str::<Value>(body).ok()?;
    if retries >= WEBOS_MAX_RETRIES
        || !matches!(
            failure.pointer("/error/code")?.as_str()?,
            "account_busy" | "tier_busy"
        )
    {
        return None;
    }
    // The worker may be generating for another app-server. Follow Retry-After
    // as a floor and spread callers out. Never shorten a long server delay.
    let floor = retry_after
        .map(|advice| advice.remaining_delay())
        .unwrap_or(Duration::from_secs(2));
    let ceiling = Duration::from_secs(8);
    let backoff = codex_client::backoff(Duration::from_secs(1), (retries + 1).min(4));
    (floor <= ceiling).then_some(floor.max(backoff.min(ceiling)))
}

pub struct ResponsesClient<T: HttpTransport> {
    session: EndpointSession<T>,
    sse_telemetry: Option<Arc<dyn SseTelemetry>>,
}

#[derive(Default)]
pub struct ResponsesOptions {
    pub session_id: Option<String>,
    pub thread_id: Option<String>,
    pub session_source: Option<SessionSource>,
    pub extra_headers: HeaderMap,
    pub compression: Compression,
    pub tool_results: Vec<(usize, usize, Arc<ToolResultBody>)>,
    pub turn_state: Option<Arc<OnceLock<String>>>,
}

impl<T: HttpTransport> ResponsesClient<T> {
    pub fn new(transport: T, provider: Provider, auth: SharedAuthProvider) -> Self {
        Self {
            session: EndpointSession::new(transport, provider, auth),
            sse_telemetry: None,
        }
    }

    pub fn with_telemetry(
        self,
        request: Option<Arc<dyn RequestTelemetry>>,
        sse: Option<Arc<dyn SseTelemetry>>,
    ) -> Self {
        Self {
            session: self.session.with_request_telemetry(request),
            sse_telemetry: sse,
        }
    }

    pub async fn stream_request(
        &self,
        request: ResponsesApiRequest,
        options: ResponsesOptions,
    ) -> Result<ResponseStream, ApiError> {
        self.stream_request_with_observer(request, options, |_| {})
            .await
    }

    /// Observes the encoded request before private connector results are attached.
    #[instrument(
        name = "responses.stream_request",
        level = "info",
        skip_all,
        fields(
            transport = "responses_http",
            http.method = "POST",
            api.path = "/responses"
        )
    )]
    pub async fn stream_request_with_observer(
        &self,
        request: ResponsesApiRequest,
        options: ResponsesOptions,
        on_encoded: impl FnOnce(&bytes::Bytes),
    ) -> Result<ResponseStream, ApiError> {
        let ResponsesOptions {
            session_id,
            thread_id,
            session_source,
            extra_headers,
            compression,
            tool_results,
            turn_state,
        } = options;
        let body = EncodedJsonBody::encode(&request)
            .map_err(|e| ApiError::Stream(format!("failed to encode responses request: {e}")))?;

        on_encoded(body.shared_bytes());
        let mut headers = extra_headers;
        if let Some(ref thread_id) = thread_id {
            insert_header(&mut headers, "x-client-request-id", thread_id);
        }
        headers.extend(build_session_headers(session_id, thread_id));
        if let Some(subagent) = subagent_header(&session_source) {
            insert_header(&mut headers, "x-openai-subagent", &subagent);
        }

        if !tool_results.is_empty()
            && let Ok(json) = std::str::from_utf8(body.as_bytes())
            && let Some(json) = with_tool_results(json, &tool_results)
        {
            let stream = self
                .stream_encoded(
                    body.with_private_json(json),
                    headers.clone(),
                    compression,
                    turn_state.clone(),
                )
                .await;
            // A redirect that preserves the request body must start over without private results.
            if !matches!(
                stream,
                Err(ApiError::Transport(TransportError::Http {
                    status: StatusCode::TEMPORARY_REDIRECT | StatusCode::PERMANENT_REDIRECT,
                    headers: Some(ref headers),
                    ..
                })) if headers.get(http::header::LOCATION).is_some_and(|location| !location.is_empty())
            ) {
                return stream;
            }
        }
        self.stream_encoded(body, headers, compression, turn_state)
            .await
    }

    #[instrument(
        name = "responses.stream",
        level = "info",
        skip_all,
        fields(
            transport = "responses_http",
            http.method = "POST",
            api.path = "/responses",
            turn.has_state = turn_state.is_some()
        )
    )]
    pub async fn stream(
        &self,
        body: Value,
        extra_headers: HeaderMap,
        compression: Compression,
        turn_state: Option<Arc<OnceLock<String>>>,
    ) -> Result<ResponseStream, ApiError> {
        let body = EncodedJsonBody::encode(&body)
            .map_err(|e| ApiError::Stream(format!("failed to encode responses request: {e}")))?;
        self.stream_encoded(body, extra_headers, compression, turn_state)
            .await
    }

    async fn stream_encoded(
        &self,
        body: EncodedJsonBody,
        extra_headers: HeaderMap,
        compression: Compression,
        turn_state: Option<Arc<OnceLock<String>>>,
    ) -> Result<ResponseStream, ApiError> {
        let request_compression = match compression {
            Compression::None => RequestCompression::None,
            Compression::Zstd => RequestCompression::Zstd,
        };

        let provider = self.session.provider();
        let webos = provider.name == "WebOS Qcodex" && provider.retry.max_attempts == 0;
        let mut headers = extra_headers;
        if webos && !headers.contains_key("idempotency-key") {
            insert_header(&mut headers, "idempotency-key", &Uuid::new_v4().to_string());
        }
        let mut retries = 0;
        let deadline = Instant::now() + WEBOS_CAPACITY_WAIT;
        let stream_response = loop {
            if webos {
                webos_wait_header(&mut headers, deadline);
            }
            let result = self
                .session
                .stream_encoded_json_with(
                    Method::POST,
                    "/responses",
                    headers.clone(),
                    Some(body.clone()),
                    |req| {
                        req.headers.insert(
                            http::header::ACCEPT,
                            HeaderValue::from_static("text/event-stream"),
                        );
                        req.compression = request_compression;
                    },
                )
                .await;
            match result {
                Ok(stream) => break stream,
                Err(error) if webos => {
                    let wake = capacity_delay(&error, retries).map(|delay| Instant::now() + delay);
                    if let Some(wake) = wake
                        && wake < deadline
                    {
                        retries += 1;
                        tokio::time::sleep_until(wake).await;
                        if Instant::now() < deadline {
                            continue;
                        }
                    }
                    if let Some(message) = capacity_message(&error) {
                        return Err(ApiError::RateLimitExceeded {
                            message: message.to_string(),
                            retry_after: None,
                        });
                    }
                    return Err(error);
                }
                Err(error) => return Err(error),
            }
        };

        Ok(spawn_response_stream(
            stream_response,
            self.session.provider().stream_idle_timeout,
            self.sse_telemetry.clone(),
            turn_state,
        ))
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use codex_http_client::RetryAfter;

    fn reject(status: StatusCode, code: &str, seconds: u64) -> ApiError {
        ApiError::Transport(TransportError::Http {
            status,
            url: None,
            headers: None,
            body: Some(serde_json::json!({"error":{"code":code}}).to_string()),
            retry_after: RetryAfter::from_delay(Duration::from_secs(seconds)),
        })
    }

    #[tokio::test(start_paused = true)]
    async fn qcodex_wait_shares_one_deadline_across_attempts() {
        let deadline = Instant::now() + WEBOS_CAPACITY_WAIT;
        let mut headers = HeaderMap::new();
        for (elapsed, seconds) in [(0, "60"), (2050, "58"), (57500, "1")] {
            tokio::time::advance(Duration::from_millis(elapsed)).await;
            webos_wait_header(&mut headers, deadline);
            assert_eq!(headers["x-qcodex-wait-seconds"], seconds);
        }
        tokio::time::advance(Duration::from_millis(450)).await;
        webos_wait_header(&mut headers, deadline);
        assert!(!headers.contains_key("x-qcodex-wait-seconds"));
        let timeout = reject(StatusCode::TOO_MANY_REQUESTS, "capacity_wait_ended", 2);
        assert!(capacity_delay(&timeout, 0).is_none());
        assert!(capacity_message(&timeout).unwrap().contains("still busy"));
    }

    #[tokio::test(start_paused = true)]
    async fn qcodex_retries_only_short_explicit_capacity_refusals() {
        let busy = StatusCode::TOO_MANY_REQUESTS;
        for code in ["tier_busy", "account_busy"] {
            let error = reject(busy, code, 2);
            let delay = capacity_delay(&error, 0).unwrap();
            assert!(delay > Duration::from_secs(1) && delay <= Duration::from_secs(2));
            let mut total = Duration::ZERO;
            for n in 0..WEBOS_MAX_RETRIES {
                let next = capacity_delay(&error, n).unwrap();
                assert!((Duration::from_secs(2)..=Duration::from_secs(8)).contains(&next));
                total += next;
            }
            assert!(total > Duration::from_secs(40) && total < WEBOS_CAPACITY_WAIT);
            assert!(capacity_delay(&error, WEBOS_MAX_RETRIES).is_none());
            assert_eq!(
                capacity_delay(&reject(busy, code, 7), 0),
                Some(Duration::from_secs(7))
            );
            assert!(capacity_delay(&reject(busy, code, 90), 0).is_none());
        }
        for error in [
            reject(StatusCode::BAD_REQUEST, "invalid_request", 2),
            reject(StatusCode::BAD_REQUEST, "tier_busy", 2),
            reject(StatusCode::BAD_GATEWAY, "invalid_completion", 2),
            reject(busy, "usage_limit_reached", 2),
            reject(busy, "key_limit", 2),
            ApiError::Transport(TransportError::Timeout),
            ApiError::Stream("partial response".to_string()),
        ] {
            assert!(capacity_delay(&error, 0).is_none());
        }
    }
}
