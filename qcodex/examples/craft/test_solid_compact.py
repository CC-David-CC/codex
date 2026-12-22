"""Run with python3 test_solid_compact.py /path/to/solidcraft-cli."""

import json
import subprocess
import sys
import tempfile
from pathlib import Path


def check_editor(cli, folder):
    args = [
        sys.executable,
        "-I",
        str(Path(__file__).with_name("craft_mcp.py")),
        "solid",
        "examples",
        cli,
        "mcp",
        "--headless",
        "--allow-path",
        folder,
        "--require-allow-path",
    ]
    with subprocess.Popen(args, stdin=-1, stdout=-1, text=True) as p:

        def rpc(method, **params):
            request = {"jsonrpc": "2.0", "method": method, "params": params}
            if method != "notifications/initialized":
                request["id"] = 1
            print(json.dumps(request), file=p.stdin, flush=True)
            if "id" in request:
                return json.loads(p.stdout.readline())["result"]

        def call(name, fail=False, **args):
            r = rpc("tools/call", name=name, arguments=args)
            assert r.get("isError", False) == fail, r
            return r["content"][0]

        rpc(
            "initialize",
            protocolVersion="2025-03-26",
            capabilities={},
            clientInfo={"name": "smoke", "version": "1"},
        )
        rpc("notifications/initialized")
        tools = rpc("tools/list")["tools"]
        assert len(tools) == 15
        inspect = next(t for t in tools if t["name"] == "inspect_design")
        for key, view in (("timeline", "summary"), ("bodies", "names")):
            variants = inspect["inputSchema"]["properties"][key]["anyOf"]
            assert {"type": "boolean"} in variants
            assert {"type": "string", "enum": [view]} in variants
        call("inspect_design", timeline="summary", bodies="names")
        call("inspect_design", timeline="full", bodies="True")
        call("inspect_design", timeline="none", bodies="False")
        call("inspect_design", True, timeline="invalid")
        hole = {"x": 0, "y": 0, "diameter": 8}
        call("create_part", True, thickness=5, diameter=24, holes=[hole, hole])
        call("create_part", True, length=10, width=10, thickness=5, holes=[hole])
        part = json.loads(
            call("create_part", thickness=5, diameter=24, holes=[hole])["text"]
        )
        assert part["verified"] and abs(part["volume_mm3"] - 2010.6193) < 0.01
        call("measure", items=[], summary=True)
        call("create_part", True, thickness=2, diameter=20)
        call("save", path="spacer.sc")
        assert (Path(folder) / "spacer.sc").is_file()
        print(
            "PASS: 15 tools, invalid and overlapping holes rejected, spacer volume, existing design guard, save"
        )


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as folder:
        check_editor(sys.argv[1], folder)
