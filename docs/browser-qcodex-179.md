# QCodex 0.179.0 for the WebOS browser guest

**20 December 2026** · [Native source 3e0f7999](https://github.com/CC-David-CC/codex/tree/3e0f7999a06db1dc2715f9eb9032b3a161c477c0) · [Browser runtime lock](https://github.com/CC-David-CC/webos-qcodex/blob/de18716d6ec49d66dcc00c91184d7ac40e89d58c1914970efd3f06015f979597/runtime-lock.json)

## Pick the right entry point

| Where you work | How to start | What the session can use |
| --- | --- | --- |
| Installed [native CLI](../qcodex/README.md) | In a project, use `qcodex --version` to check the launcher and `qcodex` to start. | The local machine’s shell and files, local configuration and the WebOS Responses service. |
| Signed WebOS browser | Open **Apps → Programming → qcodex → Open terminal**. Use Bash during startup and run `qcodex` when ready. | A disposable ARM64 Linux guest, the account’s Files under `/workspace`, saved chats and the signed browser adapter. |
| **Terminal (ARM64)** | Open the separate launcher and wait for **Shell ready**. | The smaller Alpine base image with its own shell. |

The [Rust workspace](../codex-rs/Cargo.toml) and [Python launcher](../qcodex/qcodex.py) here both specify 0.179.0. The older PC installation example in the root README targets another branch. Browser app controls come from the WebOS viewer.

## Try pausing a goal

1. Open a disposable draft in WordCraft. In browser QCodex, choose **Apps → Edit together** beside that document. Check the model and reasoning with `/model`. Try `/goal Read the linked WordCraft draft and summarize its two most important points. Leave the document unchanged.`
2. While the goal is active, enter `/goal pause`. Wait for the conversation to save. Use `/exit` to return to Bash.
3. Run `qcodex resume` and choose the same chat. Use `/goal` to inspect it. A paused goal stays idle until `/goal resume`. Use `/goal clear` to remove the goal. The conversation remains available.

A pause can arrive after a request has started. This revision keeps the pause in force while counting outstanding usage once. A late completion cannot finish the paused goal. The [goal counter](../codex-rs/ext/goal/src/accounting.rs) uses uncached input and output while active. The CC panel also includes billable work such as a title or final report.

The [native wait handler](../codex-rs/app-server/src/extensions/webos_input.rs) recognizes a pending choice from completed `mcp__files__open_document` and `mcp__weather__forecast` results. Answer a fresh list with its number or the exact path or place. A saved question gives no permission to act. The browser offered 28 app functions on `e0108600`, including 20 WordCraft, five Desktop, two Files and one Weather. The 274-function source review and the CLI’s own tools are separate counts.

## Build and verify the pair

[The ARM64 recipe](https://github.com/CC-David-CC/webos-qcodex/blob/de18716d6ec49d66dcc00c91184d7ac40e89d58c1914970efd3f06015f979597/guest/native/README.md) pins this commit, its Cargo lock, Rust 1.99.1 and `aarch64-unknown-linux-musl`. Build the matching `codex` and `bwrap` together. The CLI embeds the helper digest. Verify both against the [guest lock](https://github.com/CC-David-CC/webos-qcodex/blob/de18716d6ec49d66dcc00c91184d7ac40e89d58c1914970efd3f06015f979597/guest/guest-lock.json) before packaging the extended disk `bf9bcefb`.

For a local regression, run `cargo test --locked -p codex-goal-extension --test goal_extension_backend` from `codex-rs`. The [pause tests](../codex-rs/ext/goal/tests/goal_extension_backend.rs) cover late usage, duplicate completion and replacement. [Conversation fixtures](../qcodex/tests/conversation/README.md) cover fast typing, titles, choices and restarts with scripted replies.

## Browser evidence

- On `5a99e874`, a signed Intel Chromium run paused a goal with a reply outstanding, reopened it idle, explicitly resumed, completed and cleared it. A scripted replay tested a late completion call. On `e53b1849` a fresh browser restored the saved R730 model without generation.
- On `e0108600`, Intel UHD 620 ran a signed R730 joint edit. A new download and WordCraft reopen confirmed both the human note and the corrected quantity. SwiftShader passed separate editor link checks without inference. F2 reported deprecated launch settings for `model_reasoning_summary` and `web_search`.
- These results cover the browser guest. A 390-pixel touch fixture exercises the saved-chat interface. Physical phone performance, native ARM hardware and sustained mixed editing remain separate checks.
