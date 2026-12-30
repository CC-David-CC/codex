"""Keep discovery read-only and connect SolidCraft on its first real tool call."""

import fcntl
import os
import subprocess
import time
from contextlib import ExitStack
from pathlib import Path


def channel(directory, editor):
    try:
        port = int((directory / "current.port").read_text().strip())
        if not 1 <= port <= 65535:
            return None
        parts = (directory / f"{port}.pid").read_text().split()
        if not parts or parts[-1] != "control" or not parts[0].isdigit():
            return None
        if (Path("/proc") / parts[0] / "exe").resolve(strict=True) != editor.resolve(
            strict=True
        ):
            return None
        if (directory / f"{port}.token").is_file():
            return port
    except (OSError, ValueError):
        return None
    return None


def get_port(command):
    directory = Path(os.environ["SOLIDCRAFT_CONTROL_DIR"])
    directory.mkdir(parents=True, mode=0o700, exist_ok=True)
    editor = Path(command[0]).with_name("solidcraft")
    with (directory / "startup.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        if port := channel(directory, editor):
            return port
        with (directory / "startup.log").open("a") as log:
            proc = subprocess.Popen(
                [editor, "--new-instance", "--control", "0"],
                stdin=subprocess.DEVNULL,
                stdout=log,
                stderr=log,
                start_new_session=True,
            )
            end = time.monotonic() + 75
            while time.monotonic() < end and proc.poll() is None:
                if port := channel(directory, editor):
                    return port
                time.sleep(0.2)
        raise RuntimeError(
            f"SolidCraft could not open a linked window. See {directory}/startup.log or use --headless."
        )


class Link:
    """Use a separate CLI for menu discovery. Never edit in that session."""

    def __init__(self, command):
        self.command = command
        self.stack = ExitStack()
        self.connected = False
        self.init = None

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return self.stack.__exit__(*args)

    def attach(self, request, forward):
        if request.get("method") == "initialize":
            self.init = request
        if self.connected or request.get("method") != "tools/call":
            return None
        if not self.init:
            raise RuntimeError("Initialize SolidCraft before using a tool.")
        port = get_port(self.command)
        server = self.stack.enter_context(
            subprocess.Popen(
                [*self.command, "--connect", f"127.0.0.1:{port}"],
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                text=True,
                encoding="utf-8",
            )
        )
        reply = forward(self.init, server)
        if not reply or "result" not in reply:
            raise RuntimeError("SolidCraft refused initialization.")
        forward({"jsonrpc": "2.0", "method": "notifications/initialized"}, server)
        self.connected = True
        return server
