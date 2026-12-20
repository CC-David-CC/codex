# Qcodex conversation and typing checks

These Linux tests run the native terminal and app-server against a local instance of the WebOS LiteLLM bridge. A synthetic Chat Completions server checks requests with the WebOS gateway validator and returns scripted events. Each test uses a temporary home and working folder. The tool runs only `printf` with constant fixture text. The tests need no account, API key, project data, GPU or credits.

## What failed

A tool returned a zero byte. The native thread saved the tool result faithfully. On the next turn the old bridge sent that byte literally in Chat Completions tool text. The gateway rejected the request with HTTP 400. A restart or model switch replayed the same value. A minimal reproduction is a tool that prints `printf 'MARK0\000END0'` and a follow-up asking about the result.

The [Responses items](../../../codex-rs/protocol/src/models.rs) in the [saved rollout](../../../codex-rs/rollout/src/recorder.rs) are authoritative. Messages retain their role. Reasoning, function calls and outputs have separate types, with outputs bound to their call IDs. The [LiteLLM bridge](https://github.com/CC-David-CC/litellm/tree/018d41c2a136c56237e960a3c00cfca2d15201e5/webos) builds and checks the provider request. It makes zero bytes printable in the projected tool result only. It can show deltas before completion but commits whole items after the response is complete.

The goal extension records a named item such as `agent.goal_objective` with no call ID. A generic tool-result check used to reject that item on the very first goal request and when replaying a saved chat. The bridge now projects this context as a user message. The original saved entry stays intact. An unrelated result without an ID still fails validation.

A busy GPU, a validation error and an unpriced receipt are separate conditions. Qcodex sends the remaining time in `X-Qcodex-Wait-Seconds`. The bridge can hold a request in memory before admission and billing. Stopping while queued withdraws it. WebOS Qcodex retries only explicit pre-stream `account_busy` and `tier_busy` refusals with a stable request identity. It honors short Retry-After advice and increases the time between attempts. Pressing Esc interrupts the wait. It stops after nine retries or a minute of waiting, whichever comes first. WebOS title and recap tasks have a separate time allowance for this wait. It makes no automatic repeat of a partial answer, a quota refusal or a malformed request. The [gateway](https://github.com/CC-David-CC/WebOS/tree/3c21036a059ae1b2cee8b181944b3141887190c8/deploy/public-inference) releases completed execution slots even when the meter needs review.

## Run locally

Use this checkout's native binary and the pinned companion repositories. From the root of this repository, set `BRIDGE` to a checkout of `CC-David-CC/litellm` and `GATEWAY` to a checkout of `CC-David-CC/WebOS`. Use separate test checkouts. The upstream Python dependencies go into a throwaway virtual environment. The typing test uses `/usr/bin/tmux`.

```sh
test "$(git -C "$BRIDGE" rev-parse HEAD)" = 018d41c2a136c56237e960a3c00cfca2d15201e5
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
python qcodex/tests/conversation/goals.py
python qcodex/tests/conversation/choices.py
QKEY=.049 QRETURN=.058 QGAPS=.02,.61,.11,.86,.13 python qcodex/tests/conversation/rapid.py all
QBUSY=1 QTOOL=1 QKEY=.016 QRETURN=.016 QRUNS=2 QPARALLEL=4 QWAIT=1.85 python qcodex/tests/conversation/rapid.py all
QBUSY=1 QTOOL=1 QENTER=1 QWAIT=6.2 QAFTER=1 QRUNS=6,2 QPAUSE=.15 python qcodex/tests/conversation/rapid.py all
QBUSY=1 QTOOL=1 QENTER=1 QWAIT=6.2 QAFTER=1 QSUFFIX=1 QPAUSE=.15 python qcodex/tests/conversation/rapid.py all
QNAMEBUSY=7 QTICKS=650 QPARALLEL=3 QENTER=1 QSUFFIX=1 python qcodex/tests/conversation/rapid.py all
QDIRECTTITLE=1 QENTER=1 QTOOL=1 QAFTER=1 QSUFFIX=1 python qcodex/tests/conversation/rapid.py all
QDIRECTTITLE=1 QNAMEBUSY=2 QBUSY=1 QTICKS=470 QENTER=1 QTOOL=1 QAFTER=1 QSUFFIX=1 python qcodex/tests/conversation/rapid.py all
```

Run Python with assertions enabled. To check an upgrade, set `QFIX_BIN` to the earlier binary and `QUPGRADE` to the new binary for both `regress.py` and `goals.py`. The first process writes the history. Another process opens it with the same thread ID.

Codex 0.179 moved goal functions into the `goals` namespace. The fixture uses the function name that the real client offered through LiteLLM. A completed call on the new client must return to the saved conversation as `update_goal` in the `goals` namespace with its matching call ID. This differs from `agent.goal_objective`, which supplies context before a tool runs.

The choice test runs a local Files and Weather server and a scripted model. A completed choice must stop new automatic turns until you reply. The test restarts the app server, checks the saved wait, then selects one choice, declines both, pauses or clears the goal. It also covers a unique result and deliberately delays a tool during Stop, pause, clear, a changed objective and a quick pause and resume. Stopping during a tool or the confirmation must leave the goal paused even after restart. These checks never open user files or contact a weather service.

Set `QDIRECTTITLE=1` to advertise native JSON Schema in the local worker. The terminal fixture checks the title schema, the user text, the minimum reasoning effort and the absence of tool definitions. `QNAMEBUSY=2` simulates two capacity refusals before admitting the same naming request. The test checks that the retries share one request identity. Without `QDIRECTTITLE` the fixture covers the older structured response adapter.

## Read the results

- The app-server checks both model directions. It covers ordinary messages, reasoning followed by a tool, tool-only replies, concurrent calls, mixed items, broken argument streams, explicit Stop, 400, capacity refusals, retry exhaustion, resume, switching and compaction. It checks the saved records and the projected requests, including exact call IDs.
- The goal checks run on both models with a fresh thread and with a prior exchange. They verify one matching `update_goal` result and a completed goal after switching models and restarting the process. They also simulate the earlier HTTP 400 before any generation, switch to the fixed bridge and resume the stalled goal without rewriting its saved history.
- The bridge suite covers null and empty content with and without calls or reasoning, interrupted streams, item-specific errors, distinct caller credentials, and recaps with a next action or JSON null.
- The terminal sends five lines to every offered reasoning setting on both GPUs. It verifies ordered history on disk and on the wire, the specific effort used by the title and the absence of cancelled replies. With `QTOOL=1`, new messages wait until the tool result has been sent. `QENTER=1` sends the last characters and Return in one tmux command. `QSUFFIX=1` groups one through five final characters with Return, including the literal word “up”. `QAFTER=1` checks that a busy foreground queue finishes before naming starts. `QNAMEBUSY=7` keeps the simulated GPU busy for seven title attempts. Verify that the eventually accepted title uses the same request identity and minimum effort throughout.
- The app-server run ends with `NATIVE COMPLETE`. The goal run prints eight `PASS` lines and four expected `status 400` lines during the earlier-validator simulation. Each passing typing run ends with `TOTAL 9 9`. A failure exits nonzero. The number of requests can vary when follow-ups are grouped. Compaction retains a summary. It does not replay every old command.

A live run uses credits. For manual verification use a fresh synthetic thread, send a few short messages while a reply is in progress, and compare the transcript and the goal receipt. Repeat with the other model. Never copy a private rollout into a test fixture.
