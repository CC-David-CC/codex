# QCodex Notebook

This local launcher connects one QCodex session to a private Chromium instance running the [WebOS Notebook editor](https://github.com/CC-David-CC/notebook/tree/2c038779ecbf5790c1a8b1ee9f7ed72f3e39c4b6) and JupyterLite's Pyodide kernel. It uses the editor’s cell registry with stable IDs and revision checks, clean kernel reruns and a checked local copy export. It starts the browser on the first notebook tool call. The kernel and unsaved changes last until the server exits.

## Try it

On Linux with QCodex in `~/.local/bin`, Git, uv and Chromium support for Playwright 1.56, run `bash install.sh`. The installer uses a dedicated Python 3.12 environment, builds the pinned editor assets, runs tests and installs only the notebook shortcut. On systems unsupported by Playwright’s downloader, provide its matching Chromium and headless shell in the Playwright cache first.

```sh
qcodex-notebook --show --thinking off
qcodex-notebook --open "$HOME/Documents/ArtCraft/Agents/Notebook/mean-v2.ipynb" --cell 2 --show
```

Try asking “Use the notebook to calculate the sum of squares from 1 to 10. Run the cell, check the result and save as demo.ipynb.”

- The default is one blank code cell in a headless session. Use `--show` for an interactive editor. Agent reads use cell positions without moving the editor cursor. The launcher never attaches to existing signed tabs.
- `--open` loads a local copy of a v4 Python notebook. `--cell` counts all cells from 1, including Markdown. Choose a valid starting cell. Earlier cells do not execute automatically.
- The ten calls are `list_cells`, `read_cell`, `write_cell`, `insert_cell`, `delete_cell`, `run_cell`, `read_output`, `read_plot`, `run_all` and `save_copy`. Read the target immediately before a write or deletion. A running reply needs a later output check. Text is bounded to 6,000 characters. `read_plot` exposes a bounded PNG for visual inspection. Active HTML is filtered.
- Save with a fresh filename in `~/Documents/ArtCraft/Agents/Notebook`. The adapter checks the v4 schema, refuses an existing path and verifies file contents. The browser's own Save stays in the temporary JupyterLite workspace.
- Normal QCodex approvals apply. `--approve-notebook` preapproves all ten tools for this session, including Python execution. Use this only with trusted inputs. `--no-examples` removes the worked call sequences. Other tools, approval rules and defaults remain separate.
- The optional combined launcher selects the notebook with `qcodex --app notebook` or `qcodex-all --apps notebook`. The signed gateway and base ARM64 terminal are separate. Executed code uses Pyodide, with its own packages and virtual files. Treat notebook files and outputs as untrusted data. The local adapter supplies editor assets through Playwright and does not serve a public HTTP endpoint.

## Building and revising a project

Start with `list_cells` to see the order and previews. The same Python kernel is shared across the notebook. Positions start at 1 and include Markdown. The adapter writes code and Markdown cells. A read selects the target for the agent without moving the human cursor. Pair each write with a matching read. A mismatched write fails before changing the notebook.

```text
read_cell   {"position":1}
write_cell  {"position":1,"source":"prices = [10, 20, 30]"}
insert_cell {"position":2,"source":"total = sum(prices)"}
insert_cell {"position":3,"source":"print(total)"}
run_all     {}
save_copy   {"filename":"first.ipynb"}
insert_cell {"position":2,"source":"prices.append(40)"}
read_cell   {"position":1}
write_cell  {"position":1,"source":"prices = [15, 20, 30]"}
read_cell   {"position":4}
write_cell  {"position":4,"source":"print(len(prices), total)"}
run_all     {}
save_copy   {"filename":"edited.ipynb"}
```

Insertion shifts existing cells down and selects the new cell for the agent. Inspect `list_cells` before retrying an interrupted insertion. The first report should print 60 and the second should print 4 and 105.

Use `run_all` on trusted projects only. It restarts Python, clears code outputs and runs nonempty code cells in order. Review the returned status and outputs before saving. A Python error leaves the failing cell as the agent’s current target. For a long-running cell the editor can return `running`. Poll `read_output` and then continue with the remaining cells. Restarting Python does not undo file changes. A saved draft can contain errors or stale outputs.

[Multi-cell test record](PROJECT.md) includes the repeat that exposed a wrong-cell edit and the subsequent regression checks.

## Original single-cell test record

Local QCodex 0.179 app server with qwen4-llm-49-gpu, reasoning off. Each measured turn used the notebook MCP only. Timings include queueing and browser startup where applicable. The initial unattended harness used a policy that could not grant tool approval. That run stopped without creating a file. The following disposable tests used session-only notebook approval.

| Task | Model turns | MCP calls | Seconds | Saved output |
| --- | ---: | ---: | ---: | --- |
| Sum of squares with example | 1 | 5 | 32.79 | 385 |
| Same task without example | 1 | 5 | 19.87 | 385 |
| Diagnose and fix division by zero in cell 2 | 1 | 7 | 21.13 | 10.0 |
| Append 30 and report the count and mean in the same session | 1 | 5 | 21.30 | 4 and 15.0 |

The initial mean workflow produced correct values but an optional Markdown attachment field was null. Export now removes that invalid field and validates before writing. The table uses the fresh two-turn rerun. Both surrounding cells retained their content. One comparison per menu cannot establish a speed advantage.

Run `~/.local/share/qcodex/notebook/.venv/bin/python test_notebook.py -v` for browser regression checks. These include a simulated collaborator edit, stale-operation refusal, output invalidation, delayed execution, truncation, invalid arguments and overwrite refusal. The human edit is simulated through the Jupyter model. No simultaneous typing or live gateway deployment was tested.

The installed launcher also reopened the final three-cell file in a fresh QCodex app-server session. Direct MCP calls read the saved output and reran cell 2, reproducing 4 and 15.0.

A reasoning-off QCodex run through `qcodex --app notebook` completed the first three project checkpoints in 21 tool calls. The saved files contained totals of 60, 100 and 105. The prior seven-checkpoint trial in `PROJECT.md` used the earlier desktop adapter.
