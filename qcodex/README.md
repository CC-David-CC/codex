# Qcodex

Qcodex runs this fork's Codex CLI against the WebOS model catalog. It sends Responses API requests directly to `https://api.ksu.codes/v1/responses` using your WebOS account key. A shared service on the gateway translates the request. Shell and file tools run on the machine running Qcodex.

Start with the [Linux quickstart](../README.md#build-qcodex-in-ubuntu) or [Windows 11 / WSL 2 quickstart](../README.md#set-up-ubuntu-with-wsl-2) to build the CLI, connect your WebOS key and run a first session. If you already have the command, run `qcodex key` and then `qcodex -m qwen4-llm-49-gpu`.

## Continue a partial assistant reply

Try [three copyable examples](examples/continue-reply/README.md) for stdin,
a prefix file and a short conversation. Use the local preview first.
The explicit command uses Chat Completions and generates one suffix without
tools. Add `--receipt` to check settled CC and token counts on a metered
worker. Your normal Codex session and the source text stay intact.

## Explore a saved conversation

Install [Workflows](https://github.com/CC-David-CC/workflows) at `~/.local/bin/workflows` or set `QCODEX_WORKFLOWS_BIN` to its absolute executable path. The launcher enables it for interactive sessions. `QCODEX_WORKFLOWS=off` turns off automatic startup. Scripted exec sessions and app servers remain independent.

Start with `qcodex --graph design`. After completing a turn, enter the following commands in the main chat.

```text
/tree pcc anchor
/btw --on pcc --ahead --as review Test the plan against the edge cases.
/tree pcc review
```

Anchoring selects the latest completed turn in the local chat. All graph forks can use that history, so only open the graph with clients you trust. A new graph without an anchor can instead start from explicit facts with `/btw --on pcc --base FACTS`. That submits a billed acknowledgement. The three look-ahead turns have separate receipts. The displayed input reuse is measured for each turn and may be zero.

### Inspect the project on a branch

After anchoring, try these in the same chat.

```text
/btw --on pcc --tools --as inspect Read README.md. Quote the build command.
/btw --on pcc --from inspect --as explain Explain that command.
/btw --on pcc --from base --evidence explain --as revise Update the plan.
```

Graph questions default to text only. `--tools` permits local inspection and shell checks under the read-only sandbox for this turn. File content and command results can reach the selected model. Tools do not carry over to the next question. To enable inspection throughout a proposal, critique and revision, use `/btw --on pcc --ahead --tools --as review Check the build instructions.` Each step allows up to four model requests of 1,024 output tokens each. Adjust with `--max-requests` and `--max-tokens`. A tool result usually needs another model request for the answer. Receipts include follow-ups.

Qcodex sends the fork through the WebOS Responses API. It saves the model, ordered tool definitions and reasoning effort for each new turn in the private `pcc-prefix-v1` directory in its Codex home. This lets a fork keep the parent prompt prefix across restarts. The native tool router checks actual access separately. It blocks tool execution for text-only turns and excludes MCP, edits and subagents from inspection turns. A parent from an older release may have no saved definitions. To start with a recorded prefix, launch the updated pair, finish a new turn and anchor it in a fresh graph.

Use ordinary `/btw` for a quick side question. Use `/fork` for a full working chat, then `/tree pcc save finding "exact quote"` to save just that text from the most recent completed answer. Reopen `qcodex --graph design` and use `/tree pcc finding` or `/btw --on pcc --from base --evidence finding Revise the plan.`

The private `--workflow-turn` interface uses the paired Qcodex app server. It waits for confirmation that the thread ID is saved before starting generation. It can reconcile an existing turn by ID without submitting the prompt again. Local credentials stay with Qcodex.

## Use Qcodex 0.179.0

This version pairs the Qcodex launcher with this fork's Codex 0.179.0 runtime. Open a fresh terminal and run `qcodex --version`, then `qcodex doctor`. A terminal that was already running can keep an earlier program or search path. If it keeps reconnecting, check which program launched with `type -a codex qcodex`. Reopen the same chat from a new terminal in the same folder using `qcodex resume`. For a regular Codex chat, use `codex resume`. You can keep other working sessions open.

Plan mode uses an effort the WebOS worker offers. If its suggested level is missing, Qcodex keeps your selected level when available, then falls back to the worker's default. The context budget includes your input and the reply. On a 400,000-token worker, automatic compaction starts around 320,000 tokens.

This release lists three GPU routes. Examples below that use CPU workers, CPU transfers or saved CPU branches apply only to older deployments with those services.

### Worker capabilities

Run `qcodex models --json` to inspect the live catalog. Image limits come from
the selected worker’s `image_policy`. The tokenizer checks the remaining
context after encoding the images. Use `/workers` to check the advertised
per-image and upload budgets. A worker swap takes effect on the next launch.

Use `/btw QUESTION` for a side conversation on the current model. A worker
with native forks can restore a compatible prefix while keeping the parent
available. A cold or evicted prefix can require a fresh prefill. Saved jobs
and cross-host transfers have their own capability flags. Completed turns
on catalog workers show settled CC, input reuse and generated tokens. To
retrieve a delayed receipt, use `qcodex turn-usage --thread ID --turn ID --summary`.

## Start a project

Install [Qtree with Basic projects](https://github.com/CC-David-CC/qtree/blob/main/BASIC.md)
on the same Linux account. Rebuild the native CLI with this launcher, then
start a local `qcodex` session. Enter `/project` and choose **New project**.
For example, `weather-app` creates `~/Projects/weather-app` on this computer.
Review the folder trust prompt if shown. A fresh conversation opens there.

Ask Qcodex to create a file, or use your editor. Enter `/team` for **View files**,
**Run tests**, **Last result** or **Open in Desk**. Basic tests use Python
`unittest` in an isolated copy of the saved files. Your conversation can
edit the working directory directly according to the session's permissions.
Normal prompts use your WebOS model and can cost CC. The menu and tests
make no inference requests.

Choose **Open existing project** to return to a Basic folder. Switching
projects starts a clean chat and preserves the previous thread. Finish active
work and save drafts first. **All project homes** retains team workflows.
Remote workspaces and importing existing folders are outside this local flow.

## Worker controls in Qcodex 0.175.0

Finish a GPU answer in your chat, then try the following sequence.

1. Open `/workers`. Choose a CPU to see its hardware and token prices. Opening the picker is free.
2. Type `/btw --cpu --on r730 What was the batch code?`. This asks for a saved, read-only text answer with thinking off, no tools and an output budget that fits the remaining context and credit. It leaves the main conversation where it was.
3. If the CPU needs a copy, review the size and CC price. A confirmed copy is billed once after delivery. After copying, choose to send the question or view the separate warm-up quote. Neither runs automatically. When a compatible copy already exists, sending the question authorizes normal inference immediately.
4. Open `/jobs` for status, answers and actual CC. Choose a running inference job to cancel. Already processed tokens can cost CC. A submitted copy finishes verification and settlement even if you close the client.
5. Use `/tree` to inspect an earlier answer, compare two saved results, open a saved branch, or draft a question from a particular turn. CPU branches require an available current GPU checkpoint. A GPU fork can reread the selected history and charge input CC.

| Command | Effect |
|---|---|
| `/worker llm-49 gpu` | Show the rate and choose whether to use this GPU for future replies in this chat. A different GPU may need to read the whole chat. |
| `/worker r730 cpu` | Draft a saved CPU question, check a copy or quote a warm-up. |
| `/btw --gpu --on llm-49 QUESTION` | Submit a metered GPU side question. GPU workers can reread history. |
| `/transfer r730` | Check for a matching copy or review a price before copying. |
| `/prepare r730` | Review the cost of warming a saved CPU branch. A missing remote copy requires its own approval first. |
| `/prepare --btw` | Review the price of preparing the local terminal's regular CPU side instructions. |
| `/jobs JOB_UUID` | Read an individual result with the same key in the original chat. |
| `/cache` and `/cache clear` | Inspect or clear temporary copies. Named tips are separate. |

A worker is where generation happens. Your files stay in the same directory.
The launcher uses the same Qcodex home for saved forks, or connects to
the selected Unix socket. Socket mode needs the Python `websockets` package
(version 15 tested). A checkout can install it in the interpreter running the
launcher or in its private `~/.local/share/qcodex/venv`. Other remote transports
are unsupported for saved branches. Regular `/btw`, `/btw --cpu`, `/btw --gpu`,
`/copy`, `/model` and `/save-tip` retain their existing functions.

A submitted CPU job temporarily protects the exact checkpoint generation within
the worker's disk budget. Protection ends at completion or after 30 minutes.
Losing a connection after submission does not start a second request. Check
`/jobs` before retrying. It lists the 40 most recent jobs and copies for this
chat and API key. If the local app server also closed, a completed reply may
be available only in the WebOS receipt. Deleted transcripts cannot be recovered.

See [qtree](https://github.com/CC-David-CC/qtree) for independent worktrees,
Surface assignments and cross-chat navigation. Operators maintain the hardware,
tariffs and routing policy separately.

## Run

Choose a group by its server and processor. Use the same ID with `-m`, in the model picker and when starting a thread over a socket.

| Server | Model ID | One request uses |
| --- | --- | --- |
| llm-49 | `qwen4-llm-49-gpu` | One RTX 4090 |
| llm-60 | `nemochonk-llm-60-gpu` | One RTX PRO 6000 |
| r730 | `qwen4-r730-gpu` | Three Tesla P4 cards sharing one model |

Run `qcodex models` for availability and `qcodex settings` for the resolved budgets. The launcher reads each live GPU limit independently. At 800,000 tokens the default compaction trigger is 600,000. A 400,000-token deployment uses 320,000. The offline configuration stays conservative. Start a new session to refresh the list. Explicit context and compaction preferences still apply.

The context includes input, tool results and the reply. A reply can use up to 400,000 tokens, subject to available space and credit. Use `--output-tokens 2048` for a smaller allowance. NemoChonk offers Low, High and Max (`--thinking xhigh`) with Low as the QCodex default.

Desktop commands such as `qcodex-word` and `qcodex-all --apps word,grid,solid,deck,pdf` use the same model catalog. Each selected editor needs its local MCP command installed and registered.

```sh
qcodex -m qwen4-llm-49-gpu --thinking high
qcodex -m qwen4-llm-49-gpu -i screenshot.png -- "What does this screenshot show?"
qcodex -m chonk --thinking high
qcodex settings
qcodex resume
```

Put launcher settings before native Codex flags such as `--yolo`. YOLO gives shell commands full local user access and skips approval prompts.

To inspect a source file, ask “Read GameRenderer.kt and list its imports.” QCodex offers each group a built-in `read_file(path)` tool. It resolves relative paths in the selected working directory, respects session read permissions, and supplies the next byte offset for long files. After updating the CLI, relaunch QCodex to load the reader.

To paste a screenshot on Linux, select a GPU with image support, copy the image, and press **Ctrl+V** in the Qcodex prompt. The composer shows `[Image #1]` before you send. Xfce Terminal uses **Ctrl+Shift+V** for its own text paste. Qcodex loads its model catalog at launch, so reopen sessions started before image support was installed.

Press **Shift+Tab** to switch between Plan and Default. Plan uses your selected Qwen reasoning level unless you set a Plan-specific preference. To set one, open `/model` while in Plan, choose a group and reasoning level, then choose **Apply to Plan mode override** when prompted.

Click **▸ Thinking** above a reply to read its reasoning, then click **▾ Thinking** to fold it. With the keyboard, press **F4**, select the row with the arrow keys, and press **Enter**. The fullscreen chat offers the control for reasoning items that contain text. The control reads the existing chat item in memory and adds no transcript export.

## Send another message while Qcodex is working

Type your follow-up and press Enter. In a WebOS conversation it waits behind the current turn, including its tool results. You can type another follow-up immediately. Several messages can travel together in the next request. Their order stays the same. You can see what is waiting in the composer.

An automatic name uses the lowest advertised lightweight setting. For these two groups Qwen4 uses no reasoning and NemoChonk uses Low. An automatic name waits for active turns and queued follow-ups to finish. A name or recap is a separate model request that can use credits. Your main conversation keeps its selected effort.

### Get a single structured answer

Use `qcodex structured -m chonk --json-object "Return a JSON object with a color"` for a JSON object. Use `--json-schema FILE` for a supported, closed object schema with every field required, or `--grammar-file FILE` for a GBNF grammar with a root rule. Pass one option at a time. The command writes the completed answer to standard output with no added newline. A partial answer produces an error and no output. This request uses credits. Set `--max-cc` or `--output-tokens` to limit the request.

### Continue after an error

1. Qcodex asks WebOS to wait up to one minute for a busy model. The clock starts when Qcodex first sends the request. The model may take longer to answer once it starts. Press **Esc** to stop waiting. For an explicit account or model capacity refusal before generation, it can retry up to nine times within the same minute, using the same request identity. It does not repeat an interrupted generation. If capacity is still unavailable, check the last completed step before asking to continue. A busy refusal costs no credits.
2. If a saved chat stopped at “Expected a text string”, open a new terminal in the same directory and run `qcodex resume`. Choose the affected thread. Send a short follow-up, or use `/goal resume` for a paused goal. You can keep the original history. A zero byte returned by a tool is shown to the model as `\x00`.
3. If starting a goal used to show “requires a valid call ID”, keep that chat. Run `/goal` to check its status. Use `/goal resume` if it shows paused or stalled. If the goal is running, let it finish. System-generated goal descriptions now travel as separate context. A real tool result still needs a matching call ID.
4. If another validation error names a particular item, save the error location and item type. Repeating the same malformed request will produce the same error. Keep private conversation content and keys out of bug reports.

If a stream disconnects, keep the chat. Run `qcodex resume` if you closed the terminal. Check the last completed step, then ask “Check what finished and continue from there.” Review any action that may have changed a file before you ask to repeat it. An interrupted reply can end after an earlier step succeeded.

An update takes effect when you relaunch the program. Let queued input finish before closing your terminal. A process interruption can leave a draft or an unsent follow-up. [Run the isolated recovery and typing checks](tests/conversation/README.md).

## Install from this branch on Linux

Follow the [branch quickstart](../README.md#install-qcodex) for prerequisites, the build command and shell setup. The quickstart also includes a Python-only API test.

The key prompt stores a verified WebOS API key in a user-only file under `$XDG_CONFIG_HOME/qcodex` (default `~/.config/qcodex`). Use `qcodex key --replace` to switch accounts or replace a revoked key. Qcodex keeps its Codex session home under the Qcodex data directory.

`qcodex doctor` checks authenticated model discovery for free. `qcodex doctor --live` sends a billable request. The optional developer fixture commands `doctor --compaction` and `probe-thinking` still use a separate LiteLLM test environment.


## Choose where a side question runs

`/model` opens the available host and processor choices. A named group stays on the selected host. `qcodex models --json` and the app server’s `model/list` return enabled IDs. Speed selectors have been retired. Update scripts and saved sessions to use a named CPU or GPU group.

From a Qwen conversation, `/btw What did we decide?` uses the selected worker group. Use `/btw --cpu What did we decide?` or `/btw --gpu What did we decide?` to ask a side question on the same host. QCodex creates a child with its own model setting. For older conversations, choose a named worker in `/model` before starting a side question.

To keep a project starting point, wait for a reply to finish and type `/save-tip WebOS logs`. QCodex creates a named fork through that exact turn on the same worker and sends one billable preparation turn. When Qwen replies `READY`, type `/btw What did the logs show?`. Return to the named parent before asking a sibling question. Side answers stay in their own conversations. You can keep working in the original chat.

On a Surface with the lab app server, reopen the named copy with `qcodex -m qwen4-llm-49-gpu --remote "unix://$XDG_RUNTIME_DIR/qcodex-lab/app.sock" resume "WebOS logs"`. Use the same model you saved. The resume picker also lists named chats. When more than one chat has the same name, use the resume ID printed by `/save-tip`. The app server keeps the conversation text. A compatible local worker checkpoint can save a reread after a restart.

A second client on the same app-server socket can reopen a saved tip with `thread/resume` and its thread ID. Use `thread/read` with `includeTurns: true` to retrieve the completed preparation turn. A controller that needs an independent conversation can pass that turn's ID as `lastTurnId` to `thread/fork` and send its question with `turn/start` on the returned child. The interactive `/btw` command also sets up the side-conversation instructions used for checkpoint reuse.

In a second terminal, run `qcodex tip-queue --watch` to see which worker your side question is waiting for. A busy worker keeps its place as the selected destination. You can interrupt the question in the first terminal. Ctrl+C in the second terminal closes the queue display. A controller can run `qcodex tip-queue --json` for one snapshot. Gateways that report request, thread and turn IDs include them in each entry. A snapshot runs a read-only account query.

For socket control, `qcodex placement THREAD_ID --turn TURN_ID --processor cpu` prints the verified target group. Supply that full ID in the app server's `thread/fork` request, then use `turn/start` on the child. Omitting `--processor` prints the worker, request ID and available CPU/GPU choices. A different account cannot retrieve these records. Compatible checkpoints can save computation. A working side conversation can also replay its saved text.


Give each durable fork a distinct title with `/fork Descriptive name`. A socket client can name a new child using `thread/name/set` and reopen it using its thread ID.

## Read the cost of a goal

When a live `/goal` completes on a catalog worker, Qcodex requests the
receipt automatically. It covers all requests associated with that goal,
including tool follow-ups. A goal can span models. Check the corresponding
turn receipts to see which workers handled each turn. Pausing a goal or
hitting its budget does not trigger the completion summary.

Run `qcodex goal-usage --goal UUID --summary` to see settled CC, request count and the worker’s token counts. A controller can omit `--summary` to receive JSON. Already resident input is free. The API distinguishes verified RAM restores, disk restores, newly evaluated input and accepted output. The first side question on a different processor can reread the saved chat. Later questions can reuse that processor’s copy. [Live worker rates and measured side-question costs](https://github.com/CC-David-CC/WebOS/blob/webos/metered-inference/deploy/INFERENCE-PRICING.md)

## Read the cost of a turn

Qcodex 0.174.2 displays the worker, elapsed time, settled CC and cache counts after each live answer. Restart the terminal client to load an updated launcher. Existing app-server sessions keep their original runtime. The first line shows reuse across all input processed in the turn, including tool follow-ups. The timer starts at the first request and ends at final settlement. A turn can span more than one request.

For a specific app-server turn use `qcodex turn-usage --thread THREAD_UUID --turn TURN_UUID --summary`. Omit `--summary` to read JSON. A pending receipt is provisional. Goal totals still use `qcodex goal-usage`.

When the service assesses interrupted work, the summary also shows how
many requests were assessed, waived or marked for review and how many
tokens could not be classified. Use the settled `cc` field for actual
spend. Keep `assessed_cc` separate and never add it to `cc`. A goal
receipt covers the whole goal. Use turn receipts to see the worker names.

Resident tokens remained on the worker. RAM and disk counts measure restored tokens. Newly evaluated tokens required input processing. A named tip preserves a conversation fork. It cannot guarantee that a worker retains the corresponding cache.

## Manage disk copies in Qcodex 0.174.4

Wait for the current turn to finish. Type `/cache` to check this chat’s
managed disk copies. On workers with disk management enabled, an ordinary
reply updates a temporary copy. After a worker restart the next question can
reuse the saved prefix. Check the turn receipt for actual disk tokens.

`/cache clear` previews the space and approximate cost of rereading saved
tokens. Choose **Keep cache** to cancel or **Clear temporary copies** to
confirm. The command keeps chat history, named tips and shared engine memory.
A later reply can rebuild from the transcript and available attachments.
Neither command generates model tokens. Storage is currently free.

`/save-tip NAME` still uses one billable preparation turn. The receipt reports
whether a named disk copy was confirmed. Reopen the named fork with
`/resume` and choose the same worker. Its copy can be evicted under pressure,
even while its name and history remain. Older saves may be unindexed.

For scripts use `qcodex cache --thread UUID` or
`qcodex cache clear --thread UUID --summary` to preview. Confirmation expires
in one to two minutes and applies only to the copies you just inspected.

## Prepare a terminal side question in Qcodex 0.174.5

After a GPU reply, run `/cache` to see the thread ID and the command for a free quote.
In another terminal, run `qcodex prepare-cpu THREAD_UUID`. The quote lists the cost
from disk or RAM and the maximum temporary wallet hold. Only the command with
`--max-cc` starts paid work. Use the quoted command with `--turn` to pin the turn.
The limit must cover the temporary hold. The final receipt charges the measured
work. No automatic preparation runs by default.

The CPU reads the latest automatic GPU save from the same machine and processes
the terminal's side instructions. It generates no answer. Once preparation
finishes, try `/btw --cpu` in the original terminal. Another chat, a restart,
a changed template, a cleared cache or a new GPU turn can invalidate preparation.
The receipt confirms how many tokens the worker actually reused. Prepared CPU
workers support short text answers with thinking off. Use the GPU for new
conversations, tool use, images and long answers.

From 0.174.6, Qcodex checks the same order's receipt during a long preparation.
If the response stalls, a completed receipt can confirm success. Qcodex checks
the worker, tokens and cost before reporting it. These read-only checks do not
submit another preparation. If the result remains unknown, check the displayed
turn usage command before retrying.

## Check current CPU memory in Qcodex 0.174.7

After a GPU reply, `/cache` can also check the CPU workers on that machine.
The check is free. The parent count is the saved GPU input now in CPU RAM.
The other counts show extra instructions for `/btw --cpu` and saved
[qtree branches](https://github.com/CC-David-CC/app-server-play). Each
question can use one of these two sets of instructions.

A cold CPU can still use a compatible GPU save on disk. If a CPU is busy
or unreachable, a missing count is shown as unknown. Another job can evict
the copy, and a different project directory or changed permissions can
change the instructions. Check the answer's receipt to see actual reuse.

To prepare a persistent branch, open `qtree --root THREAD_UUID` on the
machine that owns the terminal chat. Press **Shift+P** on the latest GPU
turn, check the maximum cost and confirm to begin. Then press **c** on the
same GPU turn for each separate question. Lowercase **p** prepares the
terminal's `/btw --cpu`. Each preparation is optional and can spend CC.

## Copy a checkpoint to a different CPU

On a transfer-enabled account, run `/cache` in the source GPU chat for
the thread ID. In another terminal on the same Surface, request a free
quote for the latest automatic text save.

```bash
qcodex copy THREAD_UUID --to r730
```

The command shows the machine, saved tokens, payload size and CC price.
To authorize that one copy, run the printed command with its confirmation
and CC limit within five minutes. The original stays available. A LAN
copy costs 1 CC per MiB, rounded up once on verified delivery. Preparation
and questions are separate purchases. No question initiates a copy.

If the connection closes, use `qcodex copy THREAD_UUID --status JOB_UUID`.
The receipt reports the original transaction. Asking for a new quote
while the same copy is present costs zero. If the receipt shows a hold,
wait for settlement before deciding what to do next.

```bash
qtree --root THREAD_UUID --cpu r730
```

Select the latest GPU turn. Press **i** to check the cache, **Shift+P** to
review optional branch preparation and **c** to ask the chosen CPU.
Lowercase **p** still prepares local terminal side questions. The CPU can
answer short text questions with thinking off. The copy is temporary and
subject to eviction. Inspect it with `/cache` and review removal of the
thread's temporary copies with `/cache clear`. Named tips remain separate.

Copying model state does not transfer the terminal, local transcript,
project files or application permissions. Keep the original Qcodex chat
available to the client making the fork.

### Project teams (0.176)

Install [qtree](https://github.com/CC-David-CC/qtree) and its user service on each
project home. Use `/projects`, `/project NAME` or `/project local` for the
current chat. `/team` shows the home and lead. `/fanout QUESTION` previews
the scope, prices, optional preparation and approval. `/jobs`, `/tree` and
`/result RUN_ID` reopen results. `/cancel RUN_ID` stops further work.
An approved job can keep running after you close the terminal. Work already
performed can still cost CC. A project home receives the explicit brief.
Switching homes does not transfer your login or the conversation.
The native controls call the installed qtree over JSON on stdin. WebOS
credentials stay in the launcher. No project script is used as the controller.

Qcodex 0.176.1 uses a shorter read-only boundary for terminal CPU forks.
The ordinary interactive fork text stays intact. Preparation and questions
use identical boundaries. Old warm instruction prefixes may need rebuilding.

Use `/fanout --on r730 QUESTION` to restrict the team to that CPU,
or `/fanout --on llm-49,llm-60 QUESTION` for two readers. Select
**Use this saved turn again** on a completed local-lead result to draft
`/fanout --from RUN_ID `. Add the question and review the new scope.

With the updated [qtree project controller](https://github.com/CC-David-CC/qtree/blob/main/TEAMS.md),
choose a registered project and use `/fanout --edit REQUEST` to preview
isolated changes. Review the writer hosts, allowed paths, checks and prices
before approving. Use `/result RUN_ID` to reopen the report from a linked
Surface. Project homes, writer enrollment and Git permissions are managed in qtree.

For an enabled GPU and remote CPU pair, try
`/fanout --gpu-prepare --checks 2 --on r730 QUESTION` in a registered project.
The preview lists the GPU, the parent copy if needed, the extra GPU preparation
and the changed data transfer. Check `/result RUN_ID` for the shared token count,
individual questions, transfer sizes and charges. Omit `--gpu-prepare` to keep
the original CPU path. A refused preparation never buys a fallback automatically.
