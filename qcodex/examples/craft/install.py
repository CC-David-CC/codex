#!/usr/bin/env python3
"""Install optional, per-session Craft shortcuts next to a Linux QCodex launcher."""

import argparse
import json
import os
import sys
import tempfile
import tomllib
from pathlib import Path

HERE = Path(__file__).resolve().parent
NAMES = [
    line.split("\t")[0] for line in (HERE / "sources.tsv").read_text().splitlines()
]
DISPLAY_ENV = [
    "HOME",
    "DISPLAY",
    "XAUTHORITY",
    "WAYLAND_DISPLAY",
    "XDG_RUNTIME_DIR",
    "XDG_SESSION_TYPE",
    "DBUS_SESSION_BUS_ADDRESS",
    "XDG_DATA_HOME",
    "XDG_CACHE_HOME",
    "LANG",
    "LC_ALL",
    "LC_CTYPE",
    "GDK_BACKEND",
]


def pairs(directories):
    """Accept one flat directory or the output directories of independent builds."""
    found = {}
    for directory in directories:
        folder = directory.expanduser().resolve(strict=True)
        if not folder.is_dir():
            raise ValueError(f"Expected a directory at {folder}")
        for name in NAMES:
            app = name.lower()
            cli, gui = folder / (app + "-cli"), folder / app
            if not any(os.path.lexists(p) for p in (cli, gui)):
                continue
            if not all(p.is_file() and os.access(p, os.X_OK) for p in (cli, gui)):
                raise ValueError(
                    f"Need executable {cli.name} and {gui.name} together in {folder}"
                )
            if name in found and found[name] != cli:
                raise ValueError(f"Choose just one build of {name}")
            found[name] = cli
    if not found:
        raise ValueError("No desktop Craft binaries found in the supplied directories")
    return found


def registration(name, cli, directory, folder, approve):
    app = name.lower()
    args = ["mcp", "--when-closed", "launch"]
    if app == "pdfcraft":
        args.append("--compact")
    if app in ("wordcraft", "pdfcraft"):
        args += [
            "--automation-read-root",
            str(folder),
            "--automation-write-root",
            str(folder),
        ]
    elif app == "solidcraft":
        args += ["--allow-path", str(folder), "--require-allow-path"]
    # GridCraft and DeckCraft take their folders from the visible app. Passing
    # automation roots on these CLIs would select a headless session.
    command = {"command": str(cli), "args": args}
    registry = {"version": 1, "apps": [{"id": app, "name": name, **command}]}
    server = {
        **command,
        "env": {
            "CRAFT_FLAGS": "AI-MCP",
            "CRAFT_MCP_DIR": str(directory / "registry"),
            "XDG_CONFIG_HOME": str(directory / "settings"),
        },
        "env_vars": DISPLAY_ENV
        + ([] if app == "wordcraft" else ["XDG_STATE_HOME", "TMPDIR"]),
        "startup_timeout_sec": 30 if app == "wordcraft" else 40,
        "tool_timeout_sec": 120 if app == "wordcraft" else 130,
    }
    if approve:
        server["default_tools_approval_mode"] = "approve"
    return server, registry


def encode(value):
    return (json.dumps(value, indent=2) + "\n").encode()


def install(directories, approve, dry_run):
    home = Path.home()
    bin_dir = home / ".local/bin"
    qcodex = bin_dir / "qcodex"
    if not qcodex.is_file() or not os.access(qcodex, os.X_OK):
        raise ValueError(f"Install QCodex at {qcodex} first")
    data = Path(os.environ.get("XDG_DATA_HOME") or home / ".local/share") / "qcodex"
    if not data.is_absolute():
        raise ValueError("XDG_DATA_HOME must be absolute")
    config = data / "codex-home/config.toml"
    if config.exists():
        servers = tomllib.loads(config.read_text()).get("mcp_servers", {})
        for name in NAMES:
            key = name.lower()
            if key in servers and servers[key].get("enabled", True):
                raise ValueError(
                    f"{key} already loads globally. Review 'qcodex mcp get {key}' first. "
                    f"To remove that registration, use 'qcodex mcp remove {key}'."
                )

    root = data / "craft-example"
    launch = root / "launch.py"
    wrapper = root / "qcodex-wrapper.py"
    base = bin_dir / "qcodex-base"
    already_installed = qcodex.is_symlink() and qcodex.resolve() == wrapper
    if already_installed:
        if not base.is_file() or not os.access(base, os.X_OK):
            raise ValueError(f"Missing original launcher at {base}")
    elif os.path.lexists(base):
        raise ValueError(f"Already in use, leaving {base} alone")
    profiles = {}
    folders = []
    files = {
        launch: (HERE / "launch.py").read_bytes(),
        wrapper: (HERE / "qcodex-wrapper.py").read_bytes(),
    }
    for filename in (
        "craft_mcp.py",
        "recipes.json",
        "word_compact.py",
        "deck_compact.py",
        "solid_compact.py",
    ):
        files[root / filename] = (HERE / filename).read_bytes()
    for name, cli in pairs(directories).items():
        app = name.lower()
        directory = root / app
        folder = home / "Documents/ArtCraft/Agents" / name
        profiles[app], registry = registration(name, cli, directory, folder, approve)
        folders.extend([folder, directory / "settings"])
        files[directory / "registry/apps.json"] = encode(registry)
    files[root / "profiles.json"] = encode(profiles)
    links = [bin_dir / ("qcodex-" + app.removesuffix("craft")) for app in profiles]
    links.append(bin_dir / "qcodex-all")

    # Check the entire plan before writing. A repeat install may repair missing
    # links, but never overwrites a different shortcut, registration or launcher.
    for link in links:
        if os.path.lexists(link) and not (
            link.is_symlink() and link.readlink() == launch
        ):
            raise ValueError(f"Already in use, leaving {link} alone")
    for path in [*folders, *files]:
        if path.resolve() != path:
            raise ValueError(f"Check redirected path {path} before installing")
    for path, content in files.items():
        if path.exists() and (not path.is_file() or path.read_bytes() != content):
            raise ValueError(
                f"Existing example differs at {path}. See the upgrade instructions."
            )
    for path in folders:
        if path.exists() and not path.is_dir():
            raise ValueError(f"Expected a directory at {path}")

    print("Craft shortcuts", *(link.name for link in links))
    print(
        "Tool approvals",
        "preapproved for selected apps" if approve else "QCodex defaults",
    )
    if dry_run:
        print("Preview only. No files changed.")
        return
    for folder in folders:
        folder.mkdir(parents=True, exist_ok=True)
    for path, content in files.items():
        if path.exists():
            continue
        path.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.NamedTemporaryFile(dir=path.parent) as tmp:
            tmp.write(content)
            tmp.flush()
            if path in (launch, wrapper):
                os.fchmod(tmp.fileno(), 0o700)
            os.link(tmp.name, path)
    for link in links:
        if not link.is_symlink():
            link.symlink_to(launch)
    if not already_installed:
        if qcodex.is_symlink():
            base.symlink_to(qcodex.resolve())
        else:
            os.link(qcodex, base)
        pending = bin_dir / ".qcodex-craft-new"
        try:
            pending.symlink_to(wrapper)
            os.replace(pending, qcodex)
        finally:
            pending.unlink(missing_ok=True)
    print("Ready. Try qcodex --app word or qcodex --app word,grid.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "directories", nargs="+", type=Path, help="Directories containing GUI/CLI pairs"
    )
    parser.add_argument(
        "--approve", action="store_true", help="Preapprove selected Craft tools"
    )
    parser.add_argument(
        "--dry-run", action="store_true", help="Check the installation without writing"
    )
    args = parser.parse_args()
    os.umask(0o077)
    try:
        install(args.directories, args.approve, args.dry_run)
    except (OSError, ValueError) as exc:
        sys.exit(f"Craft setup failed. {exc}")


if __name__ == "__main__":
    main()
