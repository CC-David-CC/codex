# Continue an assistant reply

Use `qcodex continue-reply` when you already have the beginning of an answer.
Give it the question and the partial text, or a short conversation ending
with that text. It generates one suffix with tools disabled. It leaves the
input file and any saved Qcodex conversation alone.

Run the examples from the repository root using this branch's launcher.
If it is already installed, use `qcodex` in place of
`python3 qcodex/qcodex.py`.

## Try it without a key or credits

```sh
printf '%s' 'One, two, ' | python3 qcodex/qcodex.py continue-reply \
  -m qwen4-llm-49-gpu --prompt 'Count to three.' --stdin \
  --output-tokens 24 --dry-run
```

The preview is the [same request as the PCC example](https://github.com/CC-David-CC/Private_Context_COW/blob/db253a5e557c489f3350211b220922bc39303ddc/examples/continue-reply/count.json).
It ends with an assistant message containing a final space. The two flags
are `continue_final_message: true` and `add_generation_prompt: false`.
A preview contains the messages you supplied. Keep private examples local.

Remove `--dry-run` to request a generation. Live requests use WebOS
credits. The selected worker must explicitly advertise continuation in
its current catalog entry. Unsupported routes stop before generation.
The ordinary Responses API and session resume commands are unchanged.

## Finish a list from a file

```sh
python3 qcodex/qcodex.py continue-reply -m qwen4-llm-49-gpu \
  --prompt 'How can I check the output of a filter?' \
  --prefix-file qcodex/examples/continue-reply/prefix.txt \
  --output-tokens 80 --max-cc 2500 --dry-run
```

[The prefix file](prefix.txt) ends with a newline. The next word starts
on the following line. File and stdin input keep tabs, CRLF and trailing
spaces. Use `printf '%s'` to avoid adding an unintended newline.

## Pick up a cut-off answer with its earlier context

```sh
python3 qcodex/qcodex.py continue-reply -m qwen4-llm-49-gpu \
  --messages qcodex/examples/continue-reply/history.json \
  --output-tokens 40 --dry-run
```

[The history](history.json) says the red planet is Mars. The follow-up
asks for its moons and stops at “The two moons are Phobos and ”. Keep
only the context you want to send. Use an optional initial system message,
then alternating user and assistant messages containing text. The final
assistant message is the prefix. No tool calls or tool outputs are replayed.

## Save or inspect the result

For a live request, choose one output mode in place of `--dry-run`.

| Option | Example if the model generates “three.” |
| --- | --- |
| Default | `One, two, three.` |
| `--suffix-only` | `three.` |
| `--json` | Separate `prefix`, `suffix`, `finish_reason`, `model` and `usage` fields |

The table illustrates the scripted test. Real continuations can differ.
Text output adds no newline. Redirect to a **new** file. Shell redirection
to the input file would truncate it before Qcodex reads it.

`--output-tokens` limits new tokens and defaults to 256. The prefix counts
as input. `--max-cc` sets a spending ceiling on a metered route.
Exit 0 means the model stopped. Exit 3 preserves a partial result when the
limit was reached. To try again, review that text, supply it as the new
prefix and choose a new limit. The command never resends a generation automatically.

## Run the local checks

```sh
(cd qcodex && python3 -B -m unittest test_continue_reply)
```

The tests use a fixture catalog and scripted replies. They check the exact
request, UTF-8 input, a file left unchanged, usage, refusals, timeouts,
and the distinction between a clean stop and a partial result.

## Check the cost of one reply

Use `--receipt` to get the same token categories and settled CC as a
Qcodex turn. The following command previews the body offline. Remove
`--dry-run` for one paid request after checking the model and limits.

```sh
printf '%s' 'One, two, ' | python3 qcodex/qcodex.py continue-reply \
  -m qwen4-llm-49-gpu --prompt 'Count to three.' --stdin \
  --output-tokens 24 --max-cc 2500 --receipt --dry-run
```

Text mode writes only the reply to stdout. The receipt goes to stderr.
With `--receipt --json`, read `receipt.cc` for the settled charge, alongside
the original API token counts in `usage`. The output includes the thread
and turn IDs. The receipt distinguishes resident input, RAM and disk
restores, newly evaluated input and accepted output. The spending ceiling
is a limit. Actual charges depend on the worker and the work it did.

This option allocates a fresh thread and turn for accounting. It does
not attach the reply to an existing chat or goal. Both continuation and
turn receipts must be advertised before the paid request is sent.
While settlement is pending, `receipt.pending` is 1 and the charge is
omitted. If the receipt cannot be verified, `receipt` is null. The answer
remains usable in either case. Use the printed `qcodex turn-usage`
command to recheck without generating or paying for a second answer.
