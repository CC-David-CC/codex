#!/usr/bin/env python3
"""Register a local PhotoCraft, NoteCraft, or ProseCraft MCP silo."""

import argparse
import json
import os
import sys
from pathlib import Path


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("app", choices=("photo", "note", "prose"))
    parser.add_argument(
        "command", type=Path, help="Absolute path to the app CLI or Node binary"
    )
    parser.add_argument("--entrypoint", type=Path, help="ProseCraft MCP dist/index.js")
    parser.add_argument(
        "--data", type=Path, help="Agent directory or open-folder sync root"
    )
    opt = parser.parse_args()
    command = opt.command.expanduser().resolve(strict=True)
    if not command.is_file() or not os.access(command, os.X_OK):
        parser.error("Command must be executable")
    folder = (
        (
            opt.data
            or Path.home() / "Documents/ArtCraft/Agents" / (opt.app.title() + "Craft")
        )
        .expanduser()
        .resolve()
    )
    if opt.app == "photo":
        if opt.entrypoint:
            parser.error("--entrypoint is for ProseCraft")
        args = [
            "mcp",
            "--headless",
            "--no-gpu",
            "--automation-read-root",
            str(folder),
            "--automation-write-root",
            str(folder),
        ]
    elif opt.app == "note":
        if opt.entrypoint:
            parser.error("--entrypoint is for ProseCraft")
        args = ["mcp", "--notebooks", str(folder)]
    else:
        if not opt.entrypoint or not opt.entrypoint.expanduser().resolve().is_file():
            parser.error("ProseCraft needs an existing --entrypoint")
        args = [str(opt.entrypoint.expanduser().resolve())]
    profile = {"command": str(command), "args": args, "tool_timeout_sec": 120}
    if opt.app == "prose":
        profile["env"] = {"PROSECRAFT_OPEN_DIR": str(folder)}
    bindir = Path.home() / ".local/bin"
    launch = bindir / "qcodex-all"
    if not launch.is_file() or not os.access(launch, os.X_OK):
        parser.error("Install the combined QCodex launcher first")
    link = bindir / ("qcodex-" + opt.app)
    if os.path.lexists(link) and not (
        link.is_symlink() and link.resolve() == launch.resolve()
    ):
        parser.error(f"Existing shortcut belongs to another installation: {link}")
    silo = Path.home() / ".local/share/qcodex/silos" / opt.app
    path = silo / "profile.json"
    content = json.dumps(profile, indent=2) + "\n"
    if path.exists() and path.read_text() != content:
        parser.error(f"Existing profile differs: {path}")
    os.umask(0o077)
    folder.mkdir(parents=True, exist_ok=True, mode=0o700)
    silo.mkdir(parents=True, exist_ok=True, mode=0o700)
    if not path.exists():
        with path.open("x") as out:
            out.write(content)
    if not link.is_symlink():
        link.symlink_to(launch.resolve())
    print(f"Registered {opt.app} with workspace {folder}")
    print("QCodex approval defaults apply. Existing data and settings are unchanged.")


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError) as exc:
        sys.exit(f"Silo setup failed: {exc}")
