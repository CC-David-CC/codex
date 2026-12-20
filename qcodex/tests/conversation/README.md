# Qcodex conversation and typing checks

These Linux tests run the native terminal and app-server against a local instance of the WebOS LiteLLM bridge. A synthetic Chat Completions server checks requests with the WebOS gateway validator and returns scripted events. Each test uses a temporary home and working folder. The tool runs only `printf` with constant fixture text. The tests need no account, API key, project data, GPU or credits.

## What failed

A tool returned a zero byte. The native thread saved the tool result faithfully. On the next turn the old bridge sent that byte literally in Chat Completions tool text. The gateway rejected the request with HTTP 400. A restart or model switch replayed the same value. A minimal reproduction is a tool that prints `printf 'MARK0\000END0'` and a follow-up asking about the result.

The [Responses items](../../../codex-rs/protocol/src/models.rs) in the [saved rollout](../../../codex-rs/rollout/src/recorder.rs) are authoritative. Messages retain their role. Reasoning, function calls and outputs have separate types, with outputs bound to their call IDs. The [LiteLLM bridge](https://github.com/CC-David-CC/litellm/tree/229f6c4e203dc3be55f40ec94e7816a5e3a6e02a/webos) builds and checks the provider request. It makes zero bytes printable in the projected tool result only. It can show deltas before completion but commits whole items after the response is complete.

A busy GPU, a validation error and an unpriced receipt are separate conditions. WebOS Qcodex retries only explicit pre-stream `account_busy` and `tier_busy` refusals with a short delay and a stable request identity. It makes no automatic repeat of a partial answer, a quota refusal or a malformed request. The [gateway](https://github.com/CC-David-CC/WebOS/tree/3c21036a059ae1b2cee8b181944b3141887190c8/deploy/public-inference) releases completed execution slots even when the meter needs review.

## Run locally

Use this checkout's native binary and the pinned companion repositories. From the root of this repository, set `BRIDGE` to a checkout of `CC-David-CC/litellm` and `GATEWAY` to a checkout of `CC-David-CC/WebOS`. Use separate test checkouts. The upstream Python dependencies go into a throwaway virtual environment. The typing test uses `/usr/bin/tmux`.

```sh
test "$(git -C "$BRIDGE" rev-parse HEAD)" = 229f6c4e203dc3be55f40ec94e7816a5e3a6e02a
test "$(git -C "$GATEWAY" rev-parse HEAD)" = 3c21036a059ae1b2cee8b181944b3141887190c8
(cd codex-rs && cargo build --locked -p codex-cli --bin codex)
export QFIX_BIN="${CARGO_TARGET_DIR:-$PWD/codex-rs/target}/debug/codex"
test -x "$QFIX_BIN"
VENV=$(mktemp -d)
python3.12 -m venv "$VENV"
. "$VENV/bin/activate"
python -m pip install 'litellm==1.109.1' 'openai==3.66.0' 'jsonschema==4.26.0' 'aiohttp==3.14.5' 'pillow==13.0.0' 'psycopg[binary]==3.3.10'
export LITELLM_LOCAL_MODEL_COST_MAP=True LITELLM_TELEMETRY=False
export PYTHONPATH="$PWD/qcodex:$BRIDGE/webos:$GATEWAY/scripts"
(cd "$BRIDGE/webos" && python -m unittest -v)
python qcodex/tests/conversation/regress.py
QKEY=.049 QRETURN=.058 QGAPS=.02,.61,.11,.86,.13 python qcodex/tests/conversation/rapid.py all
QBUSY=1 QTOOL=1 QKEY=.016 QRETURN=.016 QRUNS=2 QPARALLEL=4 QWAIT=1.85 python qcodex/tests/conversation/rapid.py all
QBUSY=1 QTOOL=1 QENTER=1 QWAIT=6.2 QAFTER=1 QRUNS=6,2 QPAUSE=.15 python qcodex/tests/conversation/rapid.py all
QBUSY=1 QTOOL=1 QENTER=1 QWAIT=6.2 QAFTER=1 QSUFFIX=1 QPAUSE=.15 python qcodex/tests/conversation/rapid.py all
```

Run Python with assertions enabled. To check an upgrade, set `QFIX_BIN` to the earlier binary and `QUPGRADE` to the new binary for `regress.py` only. The first process writes the history. Another process opens it with the same thread ID.

## Read the results

- The app-server checks both model directions. It covers ordinary messages, reasoning followed by a tool, tool-only replies, concurrent calls, mixed items, broken argument streams, explicit Stop, 400, capacity refusals, retry exhaustion, resume, switching and compaction. It checks the saved records and the projected requests, including exact call IDs.
- The bridge suite covers null and empty content with and without calls or reasoning, interrupted streams, item-specific errors, distinct caller credentials, and recaps with a next action or JSON null.
- The terminal sends five lines to every offered reasoning setting on both GPUs. It verifies ordered history on disk and on the wire, the specific effort used by the title and the absence of cancelled replies. With `QTOOL=1`, new messages wait until the tool result has been sent. `QENTER=1` sends the last characters and Return in one tmux command. `QSUFFIX=1` groups one through five final characters with Return, including the literal word “up”. `QAFTER=1` checks that a busy foreground queue finishes before naming starts.
- A passing run ends with `NATIVE COMPLETE` and `TOTAL 9 9` for each typing run. A failure exits nonzero. The number of requests can vary when follow-ups are grouped. Compaction retains a summary. It does not replay every old command.

A live run uses credits. For manual verification use a fresh synthetic thread, send a few short messages while a reply is in progress, and compare the transcript and the goal receipt. Repeat with the other model. Never copy a private rollout into a test fixture.
