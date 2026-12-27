# JupyterLite project benchmark

QCodex 0.179 used qwen4-llm-49-gpu with reasoning off. The QCodex app server received one natural-language request per turn, prefixed with “Use only notebook MCP tools.” The model chose the operations. Python ran in JupyterLite. Notebook tools were preapproved only for these synthetic sessions. No paid model requests were made from monitor-middle for this benchmark.

## Repeat comparison

| Three-turn trial | Build | Insert | Edit first and last | Total calls | Elapsed | Correct saved versions |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Individual cell runs | 12 | 17 | 22 | 51 | 128.01 s | 3/3 |
| Clean rerun with selection-only writes | 7 | 4 | 7 | 18 | 75.13 s | 2/3 |
| Clean rerun with position checks | 8 | 4 | 6 | 18 | 72.84 s | 3/3 |

The middle trial read cells 1 and 4 before writing. Both writes landed on cell 4. The model reported completion while the saved total remained 100. The revised tool requires an explicit position matching the selected cell. A new example pairs each write with a read of that same position. The final trial includes one refused insertion before the first read. The model recovered within the turn.

The first and last trials differed by 33 calls (65%) and 55.17 seconds (43%). These are single observations with different menus and variable model and kernel latency. Each took three user turns. Elapsed time sums the app-server turn durations including setup and retries. A correct file is the acceptance criterion even when an assistant response lacks a final summary.

## Replay

Run the first three prompts in one fresh notebook. Then start another QCodex session with `--open` on the third saved version and continue with the remaining four prompts. Use a new filename prefix on repeat runs. No existing file will be replaced.

1. Build a small sales project with exactly three separate Python cells. Cell 1 defines prices = [10, 20, 30]. Cell 2 computes total from prices. Cell 3 prints total. Execute all cells in order, verify output and save as sales-v01.ipynb.

2. Insert a new cell at position 2 that appends 40 to prices. Keep the three existing cells. Rerun from the top, check the final result and save as sales-v02.ipynb.

3. Revise only the first and last cells. In cell 1 change 10 to 15. In cell 4 print both the count and total with labels. Keep cells 2 and 3 unchanged. Rerun all four cells in order, check the result and save as sales-v03.ipynb.

4. Continue this sales project. Rerun it from a clean kernel and verify its existing output. Insert a new Python cell before the last cell to compute average = total / len(prices). Extend the final report to print the average too. Run the whole notebook cleanly, check the results and save sales-v04.ipynb. Report the values.

5. Change only the first cell to start with an empty prices list, and the second cell to append 8 and 12 instead of 40. Rerun the entire notebook from a fresh kernel. Check the result and save sales-v05.ipynb. Report the values.

6. Remove the append operations in cell 2 by replacing the cell with a comment. Run the whole notebook and diagnose the failure. Fix the average calculation to report 0 for an empty list, keeping the formula for nonempty data. Rerun cleanly and save sales-v06.ipynb. Report what went wrong and the final values.

7. Restore the input in cell 1 to [6, 12, 18]. Keep the empty-data guard. Run the whole project from a clean kernel, check the results and save sales-v07.ipynb. Report the values.

Run `python check_project.py ~/Documents/ArtCraft/Agents/Notebook --prefix sales-v` in the notebook virtual environment. It reads the files without executing them. It checks schema, cell counts, original cell identities and relative order, unchanged source where requested, execution counts, absence of saved errors and numeric results. It does not assess arbitrary Python programs. The regression suite separately checks an undefined variable after restart, stale selection, an attempted write at the wrong position and delayed execution.

## Full repeat after adding position checks

| Stage | Calls | Seconds | Saved result |
| --- | ---: | ---: | --- |
| Create three cells | 8 | 36.75 | Total 60 |
| Insert into position 2 | 4 | 17.05 | Total 100 |
| Edit positions 1 and 4 | 6 | 19.04 | Count 4, total 105 |
| Reopen and add an average cell | 11 | 41.47 | Average 26.25 |
| Replace inputs | 9 | 18.64 | Count 2, total 20, average 10 |
| Diagnose and fix an empty list | 7 | 28.66 | Count 0, total 0, average 0 |
| Restore data | 4 | 14.95 | Count 3, total 36, average 12 |

All seven saved checkpoints passed the file checker in 49 calls and 176.56 seconds. During the fifth turn the model selected cell 2 and attempted to write to position 1. The adapter refused. The model reread cell 1 and corrected both cells without a user hint. During the sixth turn the clean run stopped at cell 4 with a division by zero. The model added an empty-list guard, then reran the project. That guard remained in place for the seventh turn.

The three direct regression tests also passed locally and on monitor-middle. The model trials were driven from the local PC. The monitor-middle checks used direct tool calls.
