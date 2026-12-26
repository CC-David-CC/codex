//! Qcodex's GPU templates put tool definitions before the message history.
//! Preserve their byte order for an exact fork. These declarations confer no
//! authority. The child router independently limits every tool invocation.
use super::CodexErr;
use super::CodexResponsesMetadata;
use super::ResponsesApiRequest;
use super::Result;
use serde::Deserialize;
use serde::Serialize;
use serde_json::value::RawValue;
use std::path::Path;
use std::path::PathBuf;
use std::sync::Arc;
use std::sync::atomic::AtomicUsize;
use std::sync::atomic::Ordering;
use tempfile::NamedTempFile;
use uuid::Uuid;

#[derive(Serialize, Deserialize)]
struct Manifest {
    model: String,
    tools: Box<RawValue>,
    effort: Option<serde_json::Value>,
}

fn path(dir: &Path, thread: &str, turn: &str) -> Option<PathBuf> {
    let thread = Uuid::parse_str(thread).ok()?;
    let turn = Uuid::parse_str(turn).ok()?;
    Some(dir.join(format!("{thread}.{turn}.json")))
}

fn write(path: &Path, manifest: &Manifest) -> std::io::Result<()> {
    let mut file = NamedTempFile::new_in(path.parent().ok_or(std::io::ErrorKind::InvalidInput)?)?;
    serde_json::to_writer(&mut file, manifest)?;
    file.persist(path).map_err(|err| err.error)?;
    Ok(())
}

fn invalid() -> CodexErr {
    CodexErr::InvalidRequest(
        "Cannot reuse this Qcodex turn's tool definitions. Check its model and saved history."
            .into(),
    )
}

fn inherited(dir: &Path, parent: &str, turn: &str, model: &str) -> Result<Manifest> {
    let path = path(dir, parent, turn).ok_or_else(invalid)?;
    let file = std::fs::File::open(path).map_err(|_| invalid())?;
    let schema: Manifest = serde_json::from_reader(file).map_err(|_| invalid())?;
    if schema.model != model || !schema.tools.get().starts_with('[') {
        return Err(invalid());
    }
    Ok(schema)
}

fn admit(count: &AtomicUsize, limit: usize) -> Result<()> {
    if count.fetch_add(1, Ordering::Relaxed) >= limit {
        return Err(CodexErr::InvalidRequest(
            "Qcodex branch reached its request allowance.".into(),
        ));
    }
    Ok(())
}

pub(super) fn prepare(
    request: &mut ResponsesApiRequest,
    metadata: &CodexResponsesMetadata,
    requests: &AtomicUsize,
) -> Result<()> {
    let Some(root) = std::env::var_os("QCODEX_PCC_MANIFESTS") else {
        return Ok(());
    };
    let dir = Path::new(&root);
    let access = std::env::var_os("QCODEX_PCC_ACCESS");
    let Some(target) = metadata
        .turn_id
        .as_deref()
        .and_then(|turn| path(dir, &metadata.thread_id, turn))
    else {
        return if access.is_some() {
            Err(invalid())
        } else {
            Ok(())
        };
    };
    if access.is_some() {
        let limit = std::env::var("QCODEX_PCC_REQUESTS")
            .ok()
            .and_then(|s| s.parse().ok())
            .ok_or_else(invalid)?;
        admit(requests, limit)?;
    }
    let manifest =
        if let Some(turn) = std::env::var_os("QCODEX_PCC_FROM_TURN").filter(|_| access.is_some()) {
            let parent = metadata.forked_from_thread_id.ok_or_else(invalid)?;
            let schema = inherited(
                dir,
                &parent.to_string(),
                turn.to_str().ok_or_else(invalid)?,
                &request.model,
            )?;
            let tools: Arc<RawValue> = schema.tools.clone().into();
            request.tools = Some(tools.into());
            if let (Some(reasoning), Some(effort)) = (&mut request.reasoning, &schema.effort) {
                reasoning.effort = serde_json::from_value(effort.clone()).map_err(|_| invalid())?;
            }
            schema
        } else {
            let Some(tools) = &request.tools else {
                return Ok(());
            };
            Manifest {
                model: request.model.clone(),
                tools: serde_json::value::to_raw_value(tools)?,
                effort: request
                    .reasoning
                    .as_ref()
                    .and_then(|r| r.effort.as_ref())
                    .map(serde_json::to_value)
                    .transpose()?,
            }
        };
    if let Err(error) = write(&target, &manifest) {
        if access.is_some() {
            return Err(invalid());
        }
        tracing::warn!(kind = ?error.kind(), "Could not save the Qcodex fork manifest");
    }
    Ok(())
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn preserves_order_and_requires_exact_turn_and_model() {
        let dir = tempfile::tempdir().unwrap();
        let thread = Uuid::new_v4().to_string();
        let turn = Uuid::new_v4().to_string();
        let tools = r#"[{"type":"function","name":"read_file","parameters":{"z":1,"a":2}}]"#;
        let schema = Manifest {
            model: "local".to_string(),
            tools: RawValue::from_string(tools.into()).unwrap(),
            effort: None,
        };
        let output = path(dir.path(), &thread, &turn).unwrap();
        write(&output, &schema).unwrap();
        assert_eq!(
            inherited(dir.path(), &thread, &turn, "local")
                .unwrap()
                .tools
                .get(),
            tools
        );
        assert!(inherited(dir.path(), &thread, &turn, "other").is_err());
        assert!(inherited(dir.path(), &turn, &thread, "local").is_err());
        assert!(path(dir.path(), "../elsewhere", &turn).is_none());
        std::fs::write(output, b"partial").unwrap();
        assert!(inherited(dir.path(), &thread, &turn, "local").is_err());
    }

    #[test]
    fn bounds_model_requests_including_tool_followups() {
        let n = AtomicUsize::new(0);
        assert!(admit(&n, 2).is_ok());
        assert!(admit(&n, 2).is_ok());
        assert!(admit(&n, 2).is_err());
    }
}
