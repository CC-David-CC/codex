#!/usr/bin/python3 -I
"""Select desktop Craft apps before starting the regular QCodex launcher."""

import os
import sys
from pathlib import Path


def main():
    args = sys.argv[1:]
    bindir = Path(sys.argv[0]).absolute().parent
    if not args or not (args[0] == "--app" or args[0].startswith("--app=")):
        os.execv(bindir / "qcodex-base", [str(bindir / "qcodex-base"), *args])
    first = args.pop(0)
    if first == "--app":
        if not args:
            sys.exit("qcodex: --app needs app names, for example word,grid")
        names = args.pop(0)
    else:
        names = first.partition("=")[2]
    while args and (names.endswith(",") or args[0].startswith(",")):
        names += args.pop(0)
    selected = names.replace(" ", "").split(",")
    if selected == ["all"]:
        chosen = []
    else:
        supported = {"word", "grid", "deck", "pdf", "solid"}
        if (
            not selected
            or any(x not in supported for x in selected)
            or len(set(selected)) != len(selected)
        ):
            sys.exit(
                "qcodex: choose unique apps from word, grid, deck, pdf, solid, or use all"
            )
        chosen = ["--apps", ",".join(selected)]
    launch = bindir / "qcodex-all"
    os.execv(launch, [str(launch), *chosen, *args])


if __name__ == "__main__":
    main()
