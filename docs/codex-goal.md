# Codex Goal 0.179.0

This test branch starts at OpenAI [rust-v0.179.0](https://github.com/openai/codex/releases/tag/rust-v0.179.0), commit [def35dcf1e9d26e96d542cbe87d9db15d088cb6b](https://github.com/openai/codex/commit/def35dcf1e9d26e96d542cbe87d9db15d088cb6b). It separates thread Goals from the reasoning shortcut introduced by [#67314](https://github.com/openai/codex/pull/67314) and the new-chat migration in [#67315](https://github.com/openai/codex/pull/67315).

## Use a fresh saved chat

Run `codex-goal` from your project, select your model with `/model`, then enter `/goal`. For the Terra test, start directly with `codex-goal -m gpt-6.1-terra` if your account lists GPT-6.1 Terra. Use the regular OpenAI login. Model availability depends on the account.

- `/goal` shows existing controls or explains how to set an objective.
- `/goal Run the tests and fix the failing parser` sets a durable thread Goal. The selected model and effort stay in place.
- `/goal pause`, `/goal resume`, `/goal edit` and `/goal clear` manage that Goal. Use `codex-goal resume <thread-id>` to reopen the thread.
- `/persistent` remains a separate, capability-checked reasoning command.

The stable `goals` feature already defaults to true. No model catalog changes that default on startup, `/new` or a directory change. Typed, queued, recalled and quick-dial commands follow the same rule. Text previously sent as literal input stays literal. The app server still enforces thread settings, permissions, user input, interruption, budget and completion. An older chat may retain `features.goals=false`. Start a fresh chat instead of editing its history. An explicit disabled feature or policy still applies.

### What resume means

`codex queue --thread <id> --message "..." --resume` adds ordinary text immediately. It asks a shared app server to load an unloaded session. A receipt confirms that the submission was queued. It does not guarantee a model reply. The queue has no delivery time. Enter `/goal resume` in the owning TUI to activate a stopped Goal. The server distinguishes `usage_limited` from a pause, a blocked task or an exhausted Goal budget. Restoring a conversation and resuming its Goal are separate actions.

## Build and install on x86-64 Linux

Use a separate checkout. Follow [the source prerequisites](install.md) and [the package builder](../scripts/codex_package/README.md). Use the pinned Rust 1.99.1 toolchain, Python 3, Just, DotSlash and the Linux development packages including ALSA, OpenSSL and libcap. The release tag may refresh the versions of workspace packages in the build copy of Cargo.lock. No dependency upgrade is needed.

From the repository root, with empty installation paths, build both official package variants. These commands use the release's prebuilt V8 files from MODULE.bazel and check their pinned digests.

```bash
set -eu
target=x86_64-unknown-linux-gnu
dest="${XDG_DATA_HOME:-$HOME/.local/share}/codex-goal"
mkdir -p "$dest" "$HOME/.local/bin"
test ! -e "$dest/runtime" && test ! -L "$dest/runtime" || exit 1
test ! -e "$HOME/.local/bin/codex-goal" && test ! -L "$HOME/.local/bin/codex-goal" || exit 1
stage=$(mktemp -d "$dest/.build.XXXXXXXX")
base=https://github.com/openai/codex/releases/download/rusty-v8-v152.2.0
export RUSTY_V8_ARCHIVE="$stage/librusty_v8_ptrcomp_sandbox_release_$target.a.gz"
export RUSTY_V8_SRC_BINDING_PATH="$stage/src_binding_ptrcomp_sandbox_release_$target.rs"
for path in "$RUSTY_V8_ARCHIVE" "$RUSTY_V8_SRC_BINDING_PATH"; do
  curl -fLsS "$base/${path##*/}" -o "$path"
  grep -F "  ${path##*/}" third_party/v8/rusty_v8_152_2_0.sha256 |
    (cd "$stage" && sha256sum -c -)
done
just assemble-codex-package --target "$target" --cargo-profile release \
  --variant codex --package-dir "$stage/cli"
just assemble-codex-package --target "$target" --cargo-profile release \
  --variant codex-app-server --package-dir "$stage/server"
mv "$stage/server" "$stage/cli/app-server"
mv -T "$stage/cli" "$dest/runtime"
install -m 755 scripts/codex-goal "$HOME/.local/bin/codex-goal"
"$HOME/.local/bin/codex-goal" --version
```

Keep `~/.local/bin` on PATH. The launcher uses `exec` and the native CLI's `--no-daemon` for local interactive sessions to avoid attaching to a different build's shared server. Explicit remote connections and daemon management retain their native behavior. The companion server lives at `runtime/app-server/bin/codex-app-server`. Each package has its own manifest, code-mode host, executor, sandbox helper and ripgrep. Neither installation changes the original launchers or requires a separate credential store.

## Verification

```bash
# Run from the repository root with the V8 inputs above.
export CARGO_TARGET_DIR="${CARGO_TARGET_DIR:-$PWD/codex-rs/target}"
(cd codex-rs && cargo build -p codex-rmcp-client --bin test_stdio_server)
export CARGO_BIN_EXE_codex="$dest/runtime/bin/codex"
export CARGO_BIN_EXE_test_stdio_server="$CARGO_TARGET_DIR/debug/test_stdio_server"
just test -p codex-tui
just test -p codex-goal-extension
just test -p codex-app-server --test all -E 'test(goal)'
CODEX_REPO_ROOT="$PWD" python3 -m unittest discover -s scripts/codex_package -t scripts -p 'test_*.py'
```

The mixed-catalog regression checks the server's effective feature list, selected model and stored objective. A custom mock provider finishes one turn, continues without another user turn, pauses via the Goal tool and stays paused across a server restart.

### Results on Linux

- Release build with Rust 1.99.1. All 88 targeted terminal tests, 36 Goal extension tests, 36 selected app-server tests and 21 package builder tests passed. The custom-provider terminal replay verified a second turn without input, interrupt, resume, pause and clear. Formatting and scoped Clippy checks completed.
- Both gzip and Zstandard release archives passed 10 Linux checks each, with 3 other-platform checks skipped per archive. The tests used packaged ripgrep and Ubuntu's system Bubblewrap. Ubuntu denied user namespace operations when system Bubblewrap was hidden from PATH. Keep the supported system helper installed on such hosts. The installed files matched the tested archives.
- Live check with the built-in OpenAI provider and an authenticated mixed catalog. A fresh saved `gpt-6.1-terra` conversation showed usage for bare `/goal`, created an active Goal, wrote an integer parity module and five standard-library tests, ran them, and marked the Goal complete. The objective and completion survived exit. Every recorded turn used Terra. An independent rerun passed all five tests.
- The full release-tag TUI run initially reported 7,093 passes, 47 failures and 11 skips. All four missing-executable cases passed with the CLI and stdio test helper provided. The other 43 failures involved screen snapshots. Upstream [the tag's parent](https://github.com/openai/codex/commit/5f06090387b7b2a6c4def6726d7fb8759135bef9) uses 0.0.0 and the tag changes only the workspace version. Some snapshots include this version literally or depend on its width. The full release-tag suite is not claimed green. Unrelated snapshots are unchanged.
