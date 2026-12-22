# QCodex Notebook

This local launcher connects one QCodex session to a private Chromium instance running the [WebOS Notebook editor](https://github.com/CC-David-CC/notebook/tree/b77958f9abbeabd01d44ae651f87e249878412cc) and JupyterLite's Pyodide kernel. It uses the editor’s selected-cell API and adds a checked local copy export. It starts the browser on the first notebook tool call. The kernel and unsaved changes last until the server exits.

## Try it

On Linux with QCodex in `~/.local/bin`, Git, uv and Chromium support for Playwright 1.56, run `bash install.sh`. The installer uses a dedicated Python 3.12 environment, builds the pinned editor assets, runs tests and installs only the notebook shortcut. On systems unsupported by Playwright’s downloader, provide its matching Chromium and headless shell in the Playwright cache first.

```sh
qcodex-notebook --show --thinking off
qcodex-notebook --open "$HOME/Documents/ArtCraft/Agents/Notebook/mean-v2.ipynb" --cell 2 --show
```

Try asking “Use the notebook to calculate the sum of squares from 1 to 10. Run the cell, check the result and save as demo.ipynb.”

- The default is one blank code cell in a headless session. Use `--show` for an interactive editor. Select a different cell in that window and ask for a fresh read. The launcher never attaches to existing signed tabs.
- `--open` loads a local copy of a v4 Python notebook. `--cell` counts all cells from 1, including Markdown. Choose an editable code cell. Earlier cells do not execute automatically.
- The eight calls are `list_cells`, `read_cell`, `insert_cell`, `write_cell`, `run_all`, `run_cell`, `read_output` and `save_copy`. Use `list_cells` to inspect the notebook, `read_cell` with a position to select a code cell, and `insert_cell` to add one. `run_all` restarts Python and runs nonempty code cells in order. If a cell is still running, check its output before continuing. After a selection or source change, read again before editing. A running reply needs a later output check. Plain text reads and writes are bounded to 6,000 characters. Rich outputs from MCP runs use plain text fallbacks.
- Save with a fresh filename in `~/Documents/ArtCraft/Agents/Notebook`. The adapter checks the v4 schema, refuses an existing path and verifies file contents. The browser's own Save stays in the temporary JupyterLite workspace.
- Normal QCodex approvals apply. `--approve-notebook` preapproves all eight tools for this session, including Python execution. Use this only with trusted inputs. `--no-examples` removes the worked call sequence. Other tools, approval rules and defaults remain separate.
- This experiment leaves the combined Craft menu, signed gateway and base ARM64 terminal untouched. Executed code uses Pyodide, with its own packages and virtual files. Treat notebook files and outputs as untrusted data. The local adapter supplies editor assets through Playwright and does not serve a public HTTP endpoint.

## Test record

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
