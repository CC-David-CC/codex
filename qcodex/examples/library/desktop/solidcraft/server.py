"""Start the isolated SolidCraft example profile as an MCP stdio server."""

import argparse
import os
import sys
from hashlib import sha256
from pathlib import Path

HERE = Path(__file__).resolve().parent


def launch():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "cli", type=Path, help="Path to a trusted solidcraft-cli executable"
    )
    parser.add_argument(
        "--workspace",
        type=Path,
        default=Path.cwd(),
        help="Base directory for relative filenames",
    )
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument(
        "--show",
        action="store_true",
        help="Use the Linux desktop editor and native tabs",
    )
    mode.add_argument(
        "--project-only",
        action="store_true",
        help="Limit reads and writes to the workspace in background mode",
    )
    parser.add_argument(
        "--no-examples",
        action="store_true",
        help="Omit worked examples while keeping draft management",
    )
    args = parser.parse_args()
    cli = args.cli.expanduser().resolve(strict=True)
    project = args.workspace.expanduser().resolve(strict=True)
    if not project.is_dir() or not cli.is_file() or not os.access(cli, os.X_OK):
        parser.error("Provide an executable CLI and an existing project directory.")
    os.environ["QCODEX_CRAFT_SESSION"] = "1"
    os.environ["QCODEX_CRAFT_DIRECTORY"] = str(project)
    os.environ.pop("QCODEX_SOLID_LINK", None)
    command = [str(cli), "mcp", "--all-tools"]
    if args.show:
        if not sys.platform.startswith("linux"):
            parser.error("This linked example requires Linux.")
        editor = cli.with_name("solidcraft")
        if not editor.is_file() or not os.access(editor, os.X_OK):
            parser.error(
                "Install the matching solidcraft editor beside solidcraft-cli."
            )
        state = Path(os.getenv("XDG_STATE_HOME") or Path.home() / ".local" / "state")
        key = sha256(os.fsencode(cli)).hexdigest()[:16]
        os.environ.setdefault(
            "SOLIDCRAFT_CONTROL_DIR", str(state / "qcodex" / "solidcraft-drafts" / key)
        )
        os.environ["QCODEX_SOLID_LINK"] = "1"
    else:
        command.append("--headless")
    if args.project_only:
        command.extend(["--allow-path", str(project), "--require-allow-path"])
    else:
        command.append("--allow-any-path")
    mode = "plain" if args.no_examples else "examples"
    os.execv(
        sys.executable,
        [sys.executable, "-I", str(HERE / "craft_mcp.py"), "solid", mode, *command],
    )


if __name__ == "__main__":
    launch()
