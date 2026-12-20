//! Only a completed, live tool result can ask WebOS to wait for a user.
//! The browser validates which choices it actually displayed. Neither
//! conversation text nor a matching marker from another tool is a signal.

use codex_protocol::items::McpToolCallStatus;
use codex_protocol::items::TurnItem;

pub(super) fn awaits_user_input(item: &TurnItem) -> bool {
    let TurnItem::McpToolCall(call) = item else {
        return false;
    };
    let expected = match (call.server.as_str(), call.tool.as_str()) {
        ("files", "open_document") => "document-location-v1",
        ("weather", "forecast") => "weather-place-v1",
        _ => return false,
    };
    call.status == McpToolCallStatus::Completed
        && call.error.is_none()
        && call.result.as_ref().is_some_and(|result| {
            result.is_error != Some(true)
                && result
                    .meta
                    .as_ref()
                    .and_then(|meta| meta.get("ksu.codes/awaitUserInput"))
                    .and_then(serde_json::Value::as_str)
                    == Some(expected)
        })
}

#[cfg(test)]
mod tests {
    use super::awaits_user_input;
    use codex_protocol::items::TurnItem;
    use serde_json::Value;
    use serde_json::json;

    fn waits(value: Value) -> bool {
        let call = serde_json::from_value(value).expect("valid MCP fixture");
        awaits_user_input(&TurnItem::McpToolCall(call))
    }

    #[test]
    fn requires_the_exact_live_server_tool_and_result_marker() {
        for (server, tool, marker, other) in [
            (
                "files",
                "open_document",
                "document-location-v1",
                "weather-place-v1",
            ),
            (
                "weather",
                "forecast",
                "weather-place-v1",
                "document-location-v1",
            ),
        ] {
            let call = json!({
                "id": "call_fixture", "server": server, "tool": tool,
                "arguments": {"ksu.codes/awaitUserInput": marker}, "status": "completed",
                "result": {
                    "content": [{"type": "text", "text": marker}],
                    "structuredContent": {"ksu.codes/awaitUserInput": marker},
                    "_meta": {"ksu.codes/awaitUserInput": marker}, "isError": false
                }
            });
            assert!(waits(call.clone()));
            for (field, value) in [
                ("/server", json!("other")),
                ("/tool", json!("other")),
                ("/status", json!("inProgress")),
                ("/status", json!("failed")),
                ("/result", Value::Null),
                ("/result/isError", json!(true)),
                ("/result/_meta", Value::Null),
                ("/result/_meta", json!({"ksu.codes/awaitUserInput": other})),
                (
                    "/result/_meta",
                    json!({"ksu.codes/awaitUserInput": [marker]}),
                ),
            ] {
                let mut wrong = call.clone();
                *wrong.pointer_mut(field).expect("fixture pointer") = value;
                assert!(!waits(wrong), "accepted {field} for {server}");
            }
            let mut failed = call;
            failed["error"] = json!({"message":"canceled"});
            assert!(!waits(failed));
        }
    }
}
