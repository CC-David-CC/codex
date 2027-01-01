#!/usr/bin/python3 -I
"""Open a linked graph with the MaterialCraft editor's own desktop profile."""

import os
from pathlib import Path
import sys


def main():
    editor = Path(os.environ.pop("QCODEX_MATERIALCRAFT_EDITOR"))
    registry = Path(os.environ.pop("QCODEX_MATERIALCRAFT_REGISTRY"))
    if not editor.is_absolute() or editor.name != "materialcraft" or not registry.is_absolute():
        raise SystemExit("Expected an installed MaterialCraft editor and absolute registry directory")
    os.environ["MATERIALCRAFT"] = str(editor)
    os.environ["CRAFT_MCP_DIR"] = str(registry)
    config = os.environ.pop("QCODEX_MATERIALCRAFT_CONFIG", "")
    if config and Path(config).is_absolute():
        os.environ["XDG_CONFIG_HOME"] = config
    os.execv(editor, [str(editor), *sys.argv[1:]])


if __name__ == "__main__":
    main()
