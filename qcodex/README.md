# Qcodex

Qcodex runs this fork's Codex CLI against the WebOS Qwen fleet. It starts an authenticated loopback LiteLLM bridge for the session and sends inference requests to `https://api.ksu.codes/v1`. The four tier names are `xslow`, `slow`, `fast`, and `xfast`.

## Run

```sh
qcodex -m fast --thinking high
qcodex -m xfast -i screenshot.png -- "What does this screenshot show?"
qcodex -m xfast --thinking xhigh --compact-at 320k --yolo
qcodex settings
qcodex resume
```

Each tier advertises a 400,000-token context and defaults to auto-compaction at 320,000 tokens. Put launcher settings before native Codex flags such as `--yolo`. YOLO gives shell commands full local user access and skips approval prompts.

For a screenshot on Linux, choose `-m slow`, `-m fast` or `-m xfast`, copy the image, and press **Ctrl+V** in the Qcodex prompt. The composer shows `[Image #1]` before you send. Xfce Terminal uses **Ctrl+Shift+V** for its own text paste. The `xslow` tier accepts text only. Qcodex loads its model catalog at launch, so reopen sessions started before image support was installed.

Press **Shift+Tab** to switch between Plan and Default. Plan uses your selected Qwen reasoning level unless you set a Plan-specific preference. To set one, open `/model` while in Plan, choose a tier and reasoning level, then choose **Apply to Plan mode override** when prompted.

Click **▸ Thinking** above a reply to read its reasoning, then click **▾ Thinking** to fold it. With the keyboard, press **F4**, select the row with the arrow keys, and press **Enter**. The fullscreen chat offers the control for reasoning items that contain text. The control reads the existing chat item in memory and adds no transcript export.

## Install from this branch on Linux

From the repository root, build the fork with the [Codex package builder](../scripts/codex_package/README.md) and install the launcher and its Python dependency:

```sh
data_dir="${XDG_DATA_HOME:-$HOME/.local/share}/qcodex"
mkdir -p "$data_dir" "$HOME/.local/bin"
just assemble-codex-package --target x86_64-unknown-linux-gnu --package-dir "$data_dir/runtime"
python3 -m venv "$data_dir/venv"
"$data_dir/venv/bin/python" -m pip install 'litellm[proxy]==1.109.1'
ln -s "$PWD/qcodex/qcodex.py" "$HOME/.local/bin/qcodex"
qcodex key
```

The key prompt stores the WebOS API key in a user-only file under `$XDG_CONFIG_HOME/qcodex` (default `~/.config/qcodex`). Qcodex keeps its Codex session home under the Qcodex data directory.
