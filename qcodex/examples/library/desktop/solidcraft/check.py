"""Exercise two independent unsaved designs with the native MCP backend."""

import argparse
import json
import os
import select
import subprocess
import sys
import tempfile
from contextlib import contextmanager
from hashlib import sha256
from pathlib import Path
from zipfile import ZipFile

HERE = Path(__file__).resolve().parent
TITLE = "桜 — Harbor 7"
ARCHIVE = "07f4321c6a5112da657b1c1ab69698ca70b358eb1056d835ab0d7758052e8a4e"


def checksum(p):
    return sha256(p.read_bytes()).hexdigest()


@contextmanager
def server(cli, base, *flags):
    argv = [sys.executable, "-I", str(HERE / "server.py"), str(cli), *flags]
    with subprocess.Popen(
        argv,
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        cwd=base,
        env=dict(os.environ, SOLIDCRAFT_UPDATE_CHECK="0"),
    ) as proc:
        seq = 0
        pending = bytearray()

        def rpc(method, params, notify=False):
            nonlocal seq
            seq += 1
            request = {"jsonrpc": "2.0", "method": method, "params": params}
            if not notify:
                request["id"] = seq
            proc.stdin.write((json.dumps(request) + "\n").encode())
            proc.stdin.flush()
            if notify:
                return
            while True:
                # The server may send a notification and a reply in the same
                # write. Drain complete lines before waiting on the descriptor.
                while b"\n" not in pending:
                    if not select.select([proc.stdout], [], [], 100)[0]:
                        raise TimeoutError(method)
                    part = os.read(proc.stdout.fileno(), 65536)
                    if not part:
                        raise EOFError(method)
                    pending.extend(part)
                end = pending.index(b"\n") + 1
                reply = json.loads(pending[:end])
                del pending[:end]
                if reply.get("id") == seq:
                    assert "error" not in reply, reply
                    return reply["result"]

        def call(tool, *, rejected=False, **args):
            reply = rpc("tools/call", {"name": tool, "arguments": args})
            assert bool(reply.get("isError")) == rejected, (tool, reply)
            if rejected:
                return
            text = reply["content"][0]["text"]
            try:
                return json.loads(text)
            except ValueError:
                return text

        try:
            init = rpc(
                "initialize",
                {
                    "protocolVersion": "2025-06-18",
                    "capabilities": {},
                    "clientInfo": {"name": "tiles", "version": "1"},
                },
            )
            hints = (HERE / "worked-example.txt").read_text(encoding="utf-8").strip()
            assert (hints in init["instructions"]) == ("--no-examples" not in flags)
            rpc("notifications/initialized", {}, True)
            tools = rpc("tools/list", {})["tools"]
            assert {
                "new_design",
                "create_part",
                "import_dxf",
                "execute",
                "save",
                "open",
                "measure",
            } <= {x["name"] for x in tools}
            yield call
        finally:
            proc.stdin.close()
            try:
                proc.wait(12)
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.wait()
        assert proc.returncode == 0


def measure(call, expected, **args):
    result = call("measure", summary=True, **args)
    assert result["body_count"] == 1, result
    solid = result["bodies"][0]
    assert solid["closed"] and abs(solid["volume_mm3"] - expected) < 1e-5, solid


def exercise(cli, base, *flags):
    marker = base / (TITLE + ".sc")
    marker.write_bytes(b"existing project")
    first, second = [base / (TITLE + " " + str(i) + ".sc") for i in (2, 3)]
    with server(cli, base, *flags) as call:

        def execute(cmd, **params):
            return call("execute", command=cmd, params=params)

        a = call("new_design", name=TITLE)["document_id"]
        call("create_part", length=30, width=20, thickness=6)
        for invalid in ["", "../tile", "a/b", "a\u202eb", "x" * 241]:
            call("new_design", name=invalid, rejected=True)
        b = call("new_design", name=TITLE)["document_id"]
        assert a != b
        call("create_part", length=30, width=20, thickness=10)
        assert list(base.glob("*.sc")) == [marker]
        measure(call, 3600, document=a)
        measure(call, 6000, document=b)
        assert execute("document.list")["active_document_id"] == b
        execute("document.activate", document_id=a)
        measure(call, 3600)
        assert Path(call("save", document=a)["path"]) == first
        digest = checksum(first)
        assert Path(call("save", document=b)["path"]) == second
        assert checksum(first) == digest and checksum(second) != digest
        # Overwrite alone must never select a different open design as the source.
        untouched = checksum(second)
        params = {"path": first.name, "overwrite": True}
        call("save", document=b, rejected=True, **params)
        for cmd in ("file.save", "file.save_as", "file.copy"):
            options = (
                params
                if cmd != "file.copy"
                else {"path": second.name, "destination": first.name, "overwrite": True}
            )
            step = {"command": cmd, "params": options}
            call("execute", document=b, rejected=True, **step)
            call("batch", commands=[step], document=b, rejected=True)
        assert checksum(first) == digest and checksum(second) == untouched
        measure(call, 3600, document=a)
        measure(call, 6000, document=b)
        execute("document.activate", document_id=a)
        copy = base / "Copy.sc"
        params = {"path": first.name, "destination": copy.name}
        execute("file.copy", **params)
        copied = checksum(copy)
        call("execute", command="file.copy", params=params, rejected=True)
        assert checksum(copy) == copied and checksum(first) == digest
        assert execute("document.list")["active_document_id"] == a
        assert Path(call("save", document=a)["path"]) == first
        saved = checksum(first)
        other = base / "By another name.sc"
        assert Path(call("save", document=a, path=other.name)["path"]) == other
        assert Path(call("save", document=a)["path"]) == other
        assert checksum(first) == saved and checksum(copy) == copied
        assert marker.read_bytes() == b"existing project"
        # Reopening the same design must preserve its ID and undo stack.
        # A separate reader checks the native file without changing the tab.
        replay = call("open", path=other.name)
        assert replay["document_id"] == a and replay["already_open"]
        assert replay["disk_check"]["status"] == "opened"
        assert replay["disk_check"]["read_only"] and not replay["reloaded"]
        quiet = call("open", path=other.name, new_tab=True, screenshot=False)
        assert quiet["document_id"] == a and not quiet["reloaded"]
        assert quiet["disk_check"]["status"] == "opened"
        final = checksum(other)
        assert execute("edit.undo")["undone"]
        before = execute("document.list")
        dirty = execute("doc.open", path=other.name)
        assert dirty["document_id"] == a and dirty["dirty"]
        assert dirty["disk_check"]["status"] == "unsaved"
        quiet = call("open", path=other.name, new_tab=True, screenshot=False)
        assert quiet["document_id"] == a and quiet["dirty"]
        assert quiet["disk_check"]["status"] == "unsaved"
        assert execute("document.list") == before and checksum(other) == final
        assert call("measure")["body_count"] == 0
        execute("edit.redo")
        measure(call, 3600)
        assert checksum(other) == final
    with server(cli, base, "--project-only", "--no-examples") as check:
        for path, expected in [
            (first, 3600),
            (second, 6000),
            (copy, 3600),
            (other, 3600),
        ]:
            check("open", path=path.name)
            assert check("inspect_design")["name"] == TITLE
            measure(check, expected)
    print(
        "PASS two same-title designs, collision, selection, separate saves, copy, Save As, fresh reopens",
        *flags,
    )


def references(cli, base):
    archive = HERE / "Two-tiles.zip"
    assert checksum(archive) == ARCHIVE
    volumes = {
        "Harbor.sc": 3600,
        "Harbor 2.sc": 6000,
        "Quay.sc": 630,
        "Quay 2.sc": 3120,
        "Tile.sc": 1872,
        "Dock.sc": 2112,
    }
    with ZipFile(archive) as z, server(cli, base, "--project-only") as check:
        for member in z.namelist():
            if member.endswith(".sc"):
                name = Path(member).name
                volume = volumes.pop(name)
                (base / name).write_bytes(z.read(member))
                check("open", path=name)
                measure(check, volume)
    assert not volumes
    print("PASS all six saved references")


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Run without -O to enable assertions.")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("cli", type=Path)
    opts = parser.parse_args()
    cli = opts.cli.expanduser().resolve(strict=True)
    for flags in [(), ("--project-only",), ("--no-examples",)]:
        with tempfile.TemporaryDirectory(prefix="Tiles 桜 ") as temp:
            exercise(cli, Path(temp), *flags)
    with tempfile.TemporaryDirectory(prefix="References ") as temp:
        references(cli, Path(temp))
