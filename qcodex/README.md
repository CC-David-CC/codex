# Qcodex

Qcodex runs this fork's Codex CLI against the WebOS Qwen fleet. It sends Responses API requests directly to `https://api.ksu.codes/v1/responses` using your WebOS account key. A shared service on the gateway translates the request. Shell and file tools run on the machine running Qcodex.

Start with the [Linux quickstart](../README.md#build-qcodex-in-ubuntu) or [Windows 11 / WSL 2 quickstart](../README.md#set-up-ubuntu-with-wsl-2) to build the CLI, connect your WebOS key and run a first session. If you already have the command, run `qcodex key` and then `qcodex -m slow`.

## Run

| Qcodex tier (`-m`) | Public API model | Accepted input |
| --- | --- | --- |
| `xslow` | `qwen4-xslow` | Text only |
| `slow` | `qwen4-slow` | Text and images |
| `fast` | `qwen4-fast` | Text and images |
| `xfast` | `qwen4-xfast` | Text and images |

```sh
qcodex -m fast --thinking high
qcodex -m xfast -i screenshot.png -- "What does this screenshot show?"
qcodex -m xfast --thinking xhigh --compact-at 320k --yolo
qcodex settings
qcodex resume
```

Each tier advertises a 400,000-token context and defaults to auto-compaction at 320,000 tokens. Put launcher settings before native Codex flags such as `--yolo`. YOLO gives shell commands full local user access and skips approval prompts.

To inspect a source file, ask “Read GameRenderer.kt and list its imports.” QCodex offers each tier a built-in `read_file(path)` tool. It resolves relative paths in the selected working directory, respects session read permissions, and supplies the next byte offset for long files. After updating the CLI, relaunch QCodex to load the reader.

To paste a screenshot on Linux, select a tier with image support, copy the image, and press **Ctrl+V** in the Qcodex prompt. The composer shows `[Image #1]` before you send. Xfce Terminal uses **Ctrl+Shift+V** for its own text paste. Qcodex loads its model catalog at launch, so reopen sessions started before image support was installed.

Press **Shift+Tab** to switch between Plan and Default. Plan uses your selected Qwen reasoning level unless you set a Plan-specific preference. To set one, open `/model` while in Plan, choose a tier and reasoning level, then choose **Apply to Plan mode override** when prompted.

Click **▸ Thinking** above a reply to read its reasoning, then click **▾ Thinking** to fold it. With the keyboard, press **F4**, select the row with the arrow keys, and press **Enter**. The fullscreen chat offers the control for reasoning items that contain text. The control reads the existing chat item in memory and adds no transcript export.

## Install from this branch on Linux

Follow the [branch quickstart](../README.md#install-qcodex) for prerequisites, the build command and shell setup. The quickstart also includes a Python-only API test.

The key prompt stores a verified WebOS API key in a user-only file under `$XDG_CONFIG_HOME/qcodex` (default `~/.config/qcodex`). Use `qcodex key --replace` to switch accounts or replace a revoked key. Qcodex keeps its Codex session home under the Qcodex data directory.

`qcodex doctor` checks authenticated model discovery for free. `qcodex doctor --live` tests a completed reply for 1 CC. The optional developer fixture commands `doctor --compaction` and `probe-thinking` still use a separate LiteLLM test environment.


## Choose a speed or a host

Use `/model` to choose Xslow, Slow, Fast or Xfast. **Choose a worker** opens the host and processor list. A named group stays on that host. R730 has four CPU slots and three GPU slots. Each named group elsewhere has one slot. Run `qcodex models --json` for the same IDs available to app-server clients through `model/list`.

```sh
qcodex -m fast
qcodex -m llm-60-cpu
qcodex -m qwen4-llm-49-gpu
```

From a Qwen conversation, `/btw What did we decide?` uses the selected worker or tier. Use `/btw --cpu What did we decide?` or `/btw --gpu What did we decide?` to ask a side question on the same host. QCodex creates a child with its own model setting. For a speed shortcut it looks up the actual serving host for your last completed request. An older conversation can lack a recorded host. A new completed turn records one. Monitor-middle currently has a GPU only.

For socket control, `qcodex placement THREAD_ID --turn TURN_ID --processor cpu` prints the verified target group. Supply that full ID in the app server's `thread/fork` request, then use `turn/start` on the child. Omitting `--processor` prints the worker, request ID and available CPU/GPU choices. A different account cannot retrieve these records. Compatible checkpoints can save computation. A working side conversation can also replay its saved text.
