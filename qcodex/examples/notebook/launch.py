#!/usr/bin/python3 -I
import json
import os
from argparse import ArgumentParser
from pathlib import Path

home = Path.home()
root = home / ".local/share/qcodex/notebook"
portable = Path(__file__).resolve().parent / "runtime"
if (portable / "source/program.mjs").is_file():
    root = portable
parser = ArgumentParser(
    prog="qcodex-notebook",
    description="Use a private JupyterLite Python notebook in QCodex. Saves new files in ~/Documents/ArtCraft/Agents/Notebook. Additional arguments go to QCodex.",
    allow_abbrev=False,
)
parser.add_argument("--open", type=Path, help="Existing .ipynb to copy into memory")
parser.add_argument("--cell", type=int, default=1, help="1-based code cell position")
parser.add_argument(
    "--show",
    action="store_true",
    help="Show the browser window when a notebook tool is first used",
)
parser.add_argument("--no-examples", action="store_true")
parser.add_argument(
    "--approve-notebook",
    action="store_true",
    help="Preapprove just the eight notebook tools for this session, including Python runs and copy saves.",
)
options, rest = parser.parse_known_args()
args = [
    "-I",
    str(Path(__file__).resolve().with_name("notebook.py")),
    "--cell",
    str(options.cell),
]
if options.open:
    if not options.open.is_file() or options.open.suffix != ".ipynb":
        parser.error("Choose an existing .ipynb file")
    args.extend(["--open", str(options.open.resolve())])
if options.show:
    args.append("--show")
if options.no_examples:
    args.append("--no-examples")
cmd = str(root / ".venv/bin/python")
config = (
    "mcp_servers.notebook={command="
    + json.dumps(cmd)
    + ",args="
    + json.dumps(args)
    + (',default_tools_approval_mode="approve"' if options.approve_notebook else "")
    + ",tool_timeout_sec=240}"
)
i = 0
while i < len(rest) and rest[i].partition("=")[0] in (
    "--thinking",
    "--model",
    "-m",
    "--context-window",
    "--output-tokens",
    "--timeout",
):
    i += 1 if "=" in rest[i] else 2
launcher = str(home / ".local/bin/qcodex")
os.execv(launcher, [launcher, *rest[:i], "-c", config, *rest[i:]])
