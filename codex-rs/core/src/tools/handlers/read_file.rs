use std::collections::BTreeMap;

use codex_exec_server::GetMetadataOptions;
use codex_tools::JsonSchema;
use codex_tools::ResponsesApiTool;
use codex_tools::ToolName;
use codex_tools::ToolSpec;
use futures::TryStreamExt;
use serde::Deserialize;

use super::function_tool_environment;
use super::parse_arguments;
use super::selected_executor;
use crate::function_tool::FunctionCallError;
use crate::tools::context::FunctionToolOutput;
use crate::tools::context::ToolEnvironments;
use crate::tools::context::ToolInvocation;
use crate::tools::context::ToolPayload;
use crate::tools::context::boxed_tool_output;
use crate::tools::registry::CoreToolRuntime;
use crate::tools::registry::ToolExecutor;

const PAGE_BYTES: usize = 8192;

pub struct ReadFileHandler {
    pub(crate) include_environment_id: bool,
}

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct ReadFileArgs {
    path: String,
    #[serde(default)]
    byte_offset: u64,
    environment_id: Option<String>,
}

impl ToolExecutor<ToolInvocation> for ReadFileHandler {
    fn tool_name(&self) -> ToolName {
        ToolName::plain("read_file")
    }

    fn spec(&self) -> ToolSpec {
        let mut properties = BTreeMap::from([
            ("path".into(), JsonSchema::string(Some("Absolute file path or a path relative to the working directory.".into()))),
            ("byte_offset".into(), JsonSchema::integer(Some("For a continuation, use the next byte offset returned by the previous read. Defaults to zero.".into()))),
        ]);
        if self.include_environment_id {
            properties.insert(
                "environment_id".into(),
                JsonSchema::string(Some(
                    "Environment id. Omit to use the primary environment.".into(),
                )),
            );
        }
        ToolSpec::Function(ResponsesApiTool {
            name: "read_file".into(),
            description: "Read a UTF-8 source or text file. Large files are returned in pages."
                .into(),
            parameters: JsonSchema::object(
                properties,
                Some(vec!["path".into()]),
                Some(false.into()),
            ),
            strict: false,
            defer_loading: None,
            output_schema: None,
        })
    }

    fn supports_parallel_tool_calls(&self) -> bool {
        true
    }

    fn handle(&self, invocation: ToolInvocation) -> codex_tools::ToolExecutorFuture<'_> {
        Box::pin(async move {
            let ToolPayload::Function { arguments } = &invocation.payload else {
                return Err(FunctionCallError::RespondToModel(
                    "read_file expects function arguments".into(),
                ));
            };
            let args: ReadFileArgs = parse_arguments(arguments)?;
            let env = selected_executor(
                &invocation.environments,
                &invocation.step_context.environments,
            )?;
            let error = |detail: String| {
                FunctionCallError::RespondToModel(format!("Cannot read {}: {detail}", args.path))
            };
            let path = env
                .cwd()
                .join(&args.path)
                .map_err(|err| error(err.to_string()))?;
            let sandbox = env.sandbox_context(None);
            let fs = env.environment().get_filesystem();
            let metadata = fs
                .get_metadata(&path, GetMetadataOptions::default(), Some(&sandbox))
                .await
                .map_err(|err| error(err.to_string()))?;
            if !metadata.is_file {
                return Err(error("expected a regular file".into()));
            }
            let mut chunks = fs
                .read_file_stream(&path, Some(&sandbox))
                .await
                .map_err(|err| error(err.to_string()))?;
            let mut skip = args.byte_offset;
            let mut page = Vec::with_capacity(PAGE_BYTES + 1);
            while let Some(chunk) = chunks
                .try_next()
                .await
                .map_err(|err| error(err.to_string()))?
            {
                let skipped = skip.min(chunk.len() as u64);
                skip -= skipped;
                let available = &chunk[skipped as usize..];
                let count = available.len().min(PAGE_BYTES + 1 - page.len());
                page.extend_from_slice(&available[..count]);
                if page.len() > PAGE_BYTES {
                    break;
                }
            }
            if skip != 0 {
                return Err(error("byte_offset is past the end of the file".into()));
            }
            let output =
                format_page(&page, args.byte_offset).map_err(|detail| error(detail.into()))?;
            Ok(boxed_tool_output(FunctionToolOutput::from_text(
                output,
                Some(true),
            )))
        })
    }
}

impl CoreToolRuntime for ReadFileHandler {
    fn is_builtin_control_tool(&self) -> bool {
        true
    }

    fn environments_for_input(
        &self,
        invocation: &ToolInvocation,
    ) -> Result<ToolEnvironments, FunctionCallError> {
        function_tool_environment(invocation, |args: ReadFileArgs| args.environment_id)
    }
}

fn format_page(bytes: &[u8], offset: u64) -> Result<String, &'static str> {
    let more = bytes.len() > PAGE_BYTES;
    let page = &bytes[..bytes.len().min(PAGE_BYTES)];
    if page.contains(&0) {
        return Err("expected a UTF-8 text file, encountered a NUL byte");
    }
    let text = match str::from_utf8(page) {
        Ok(text) => text,
        Err(err) if more && err.error_len().is_none() => {
            str::from_utf8(&page[..err.valid_up_to()]).expect("valid UTF-8 prefix")
        }
        Err(_) => return Err("invalid UTF-8 or byte_offset inside a character"),
    };
    if more {
        let next = offset + text.len() as u64;
        Ok(format!(
            "{text}\n\n[More file content: call read_file with byte_offset={next}.]"
        ))
    } else {
        Ok(text.to_owned())
    }
}
