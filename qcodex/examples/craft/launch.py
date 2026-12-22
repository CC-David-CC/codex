#!/usr/bin/python3 -I
"""One QCodex login and history. Add the selected Craft servers just for this process."""

import json
import os
import sys
from pathlib import Path

# These commands and leading options belong to the WebOS launcher. Native -c
# settings must follow them and precede any native subcommand or initial prompt.
DIRECT = frozenset(
    [
        "-h",
        "--help",
        "--version",
        "structured",
        "models",
        "default",
        "configure",
        "settings",
        "key",
        "doctor",
        "copy",
        "cache",
        "turn-usage",
        "goal-usage",
        "tip-queue",
        "placement",
        "prepare-cpu",
        "thinking",
        "probe-thinking",
        "fleet-ui",
        "team-api",
        "_provider-token",
    ]
)
VALUE = frozenset(
    [
        "-m",
        "--model",
        "--thinking",
        "--reasoning-budget",
        "--compact-at",
        "--context-window",
        "--tool-output-tokens",
        "--output-tokens",
        "--timeout",
    ]
)


def toml(value):
    """Render our registration as an inline TOML table for native QCodex."""
    if isinstance(value, dict):
        return "{" + ", ".join(toml(k) + "=" + toml(v) for k, v in value.items()) + "}"
    return json.dumps(value, ensure_ascii=False)


def arguments(name, argv, servers):
    apps = {s.removesuffix("craft"): s for s in servers}
    key = name.removeprefix("qcodex-")
    if key != "all" and key not in apps:
        raise ValueError("Use an installed Craft shortcut or qcodex-all")
    selected = list(apps) if key == "all" else [key]
    full = False
    examples = True
    before = []
    i = 0
    while i < len(argv):
        flag, sep, value = argv[i].partition("=")
        if flag in VALUE or (key == "all" and flag == "--apps"):
            if not sep:
                if i + 1 == len(argv):
                    raise ValueError(f"{flag} needs a value")
                value = argv[i + 1]
            end = i + (1 if sep else 2)
            if flag == "--apps":
                selected = value.split(",")
                if not set(selected) <= apps.keys() or len(selected) != len(
                    set(selected)
                ):
                    raise ValueError("Choose unique app names from " + ", ".join(apps))
            else:
                before.extend(argv[i:end])
            i = end
        elif argv[i] == "--no-examples":
            examples = False
            i += 1
        elif argv[i] == "--full-tools":
            full = True
            i += 1
        elif argv[i] == "--":
            before.append("--")
            i += 1
            break
        else:
            break

    # With only our own flags removed, honor the launcher's management commands.
    if not before and i < len(argv) and argv[i] in DIRECT:
        return argv[i:]

    overrides = []
    for short, server in apps.items():
        if short not in selected:
            continue
        definition = servers[server]
        cli = Path(definition["command"])
        for binary in (cli, cli.with_name(server)):
            if not binary.is_file() or not os.access(binary, os.X_OK):
                raise ValueError(f"{server} needs the installed executable at {binary}")
        if not full and (examples or short in ("word", "deck", "solid")):
            adapter = Path(__file__).resolve().with_name("craft_mcp.py")
            definition = dict(
                definition,
                command=sys.executable,
                args=[
                    "-I",
                    str(adapter),
                    short,
                    "examples" if examples else "plain",
                    str(cli),
                    *definition["args"],
                ],
            )
        if full and short == "pdf":
            definition = dict(
                definition, args=[v for v in definition["args"] if v != "--compact"]
            )
        overrides.extend(["-c", f"mcp_servers.{server}=" + toml(definition)])
    return [*before, *overrides, *argv[i:]]


def main():
    # Resolve the normal launcher beside our symlink each time, including after updates.
    path = Path(sys.argv[0]).absolute()
    launcher = path.with_name("qcodex-base")
    servers = json.loads(
        Path(__file__).resolve().with_name("profiles.json").read_bytes()
    )
    args = arguments(path.name, sys.argv[1:], servers)
    if args in (["--help"], ["-h"]):
        print(
            f"{path.name} starts QCodex with its selected desktop Craft tools for this session."
        )
        if path.name == "qcodex-all":
            names = ",".join(s.removesuffix("craft") for s in servers)
            print(
                f"Choose any subset with --apps {names} or omit --apps for all installed apps."
            )
        if "wordcraft" in servers and path.name in ("qcodex-all", "qcodex-word"):
            print("WordCraft uses compact tools. Use --full-tools for the native menu.")
        if "deckcraft" in servers and path.name in ("qcodex-all", "qcodex-deck"):
            print("DeckCraft uses compact tools. Use --full-tools for the native menu.")
        if "solidcraft" in servers and path.name in ("qcodex-all", "qcodex-solid"):
            print(
                "SolidCraft uses compact tools. Use --full-tools for the native menu."
            )
        if "pdfcraft" in servers and path.name in ("qcodex-all", "qcodex-pdf"):
            print(
                "PdfCraft loads more tools on demand. Use --full-tools for its entire menu."
            )
        print(
            "Use --no-examples to hide the workflow examples and keep the same tools."
        )
        print("Run this command with mcp list to check the selection.\n", flush=True)
    os.execv(launcher, [str(launcher), *args])


if __name__ == "__main__":
    try:
        main()
    except (ValueError, KeyError, OSError) as err:
        sys.exit(f"{Path(sys.argv[0]).name} failed. {err}")
