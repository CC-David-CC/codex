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
use tracing::instrument;
use uuid::Uuid;

fn capacity_delay(error: &ApiError, retries: usize) -> Option<Duration> {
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
    if retries >= 3
        || !matches!(
            failure.pointer("/error/code")?.as_str()?,
            "account_busy" | "tier_busy"
        )
    {
        return None;
    }
    let delay = retry_after
        .map(|advice| advice.remaining_delay())
        .unwrap_or(Duration::from_secs(2))
        .max(Duration::from_millis(250));
    (delay <= Duration::from_secs(8)).then_some(delay)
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
        let stream_response = loop {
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
                    let Some(delay) = capacity_delay(&error, retries) else {
                        return Err(error);
                    };
                    retries += 1;
                    tokio::time::sleep(delay).await;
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
    async fn qcodex_retries_only_short_explicit_capacity_refusals() {
        let busy = StatusCode::TOO_MANY_REQUESTS;
        for code in ["tier_busy", "account_busy"] {
            let error = reject(busy, code, 2);
            let delay = capacity_delay(&error, 0).unwrap();
            assert!(delay > Duration::from_secs(1) && delay <= Duration::from_secs(2));
            assert!(capacity_delay(&error, 2).is_some());
            assert!(capacity_delay(&error, 3).is_none());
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
