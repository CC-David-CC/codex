"""Verify LightCraft's image and text delivery with a local MCP fixture."""

import argparse
import copy
import json
import os
from pathlib import Path
import runpy
import subprocess
import sys
import tempfile

NAMES = ("render_photo", "render_preview", "screenshot", "ui_screenshot")
IMAGE = {"type": "image", "mimeType": "image/png", "data": "aW1hZ2U="}
INFO = {"width": 150, "height": 100, "title": "Proof β"}
TEXT = {"type": "text", "text": json.dumps(INFO, ensure_ascii=False)}
EXTRA = {"type": "text", "text": "Reopened"}
MIXED = {"content": [IMAGE, TEXT], "structuredContent": INFO, "_meta": {"id": 26}}


def check_blocks(convert):
    for result in (
        None, "error", {}, {"content": [IMAGE]}, {"structuredContent": INFO},
        {**MIXED, "isError": True}, {**MIXED, "content": None},
        {**MIXED, "content": [TEXT]}, {**MIXED, "content": [{"type": "image"}]},
        {**MIXED, "content": [{**IMAGE, "data": ""}]},
        {**MIXED, "structuredContent": None},
    ):
        changed = copy.deepcopy(result)
        convert(changed)
        assert changed == result
    alternate = {"type": "text", "text": json.dumps(INFO, indent=4, sort_keys=True)}
    for blocks, append in (
        ([IMAGE, TEXT], False), ([EXTRA, IMAGE, alternate], False),
        ([IMAGE], True), ([EXTRA, IMAGE, IMAGE], True),
        ([IMAGE, {"type": "text", "text": '{"width": 150}'}], True),
        ([IMAGE, {"type": "text", "text": None}], True),
    ):
        changed = copy.deepcopy({**MIXED, "content": blocks})
        convert(changed)
        convert(changed)
        expected = blocks + ([TEXT] if append else [])
        assert changed == {"content": expected, "_meta": {"id": 26}}


CHILD = """
import json, sys
menu, mixed = json.loads(sys.argv[1])
for line in sys.stdin:
    req = json.loads(line)
    out = {"jsonrpc": "2.0", "id": req["id"]}
    if req["method"] == "tools/list":
        out["result"] = menu
    else:
        assert req["method"] == "tools/call"
        n = req["params"]["arguments"]["id"]
        if n == -1:
            out["error"] = {"code": -32602, "message": "Bad ID"}
        else:
            assert n in (26, 27)
            out["result"] = dict(mixed, isError=(n == 27))
    print(json.dumps(out), flush=True)
"""


def verify(folder):
    if not __debug__:
        raise RuntimeError("Run without -O")
    bridge = folder.resolve(strict=True) / "craft_mcp.py"
    check_blocks(runpy.run_path(str(bridge))["light_preview_result"])
    tools = [
        {"name": name, "inputSchema": {"type": "object"}, "outputSchema": {"type": "object"}}
        for name in (*NAMES, "other_tool")
    ]
    turns = [{"method": "tools/list"}]
    for tool in tools:
        for key in (26, 27, -1):
            turns.append({"method": "tools/call", "params": {
                "name": tool["name"], "arguments": {"id": key}
            }})
    data = "".join(json.dumps({"jsonrpc": "2.0", "id": i, **t}) + "\n"
                   for i, t in enumerate(turns))
    fixture = json.dumps([{"tools": tools}, MIXED])
    with tempfile.TemporaryDirectory() as work:
        for app in ("light", "photo"):
            for mode in ("examples", "plain", "full"):
                for extra in ([], ["--headless"]):
                    run = subprocess.run([
                        sys.executable, "-IB", str(bridge), app, mode,
                        sys.executable, "-IB", "-c", CHILD, fixture, *extra,
                    ], cwd=work, input=data, capture_output=True, text=True,
                        check=True, timeout=10, env={"HOME": work, "PATH": os.defpath})
                    replies = [json.loads(s) for s in run.stdout.splitlines()]
                    assert [r["id"] for r in replies] == list(range(len(turns)))
                    menu = replies[0]["result"]["tools"]
                    assert [t["name"] for t in menu] == [t["name"] for t in tools]
                    for original, tool in zip(tools, menu):
                        assert tool["inputSchema"] == original["inputSchema"]
                        if app == "light" and tool["name"] in NAMES:
                            assert "outputSchema" not in tool
                        else:
                            assert tool["outputSchema"] == original["outputSchema"]
                    for turn, reply in zip(turns[1:], replies[1:]):
                        params = turn["params"]
                        key = params["arguments"]["id"]
                        if key == -1:
                            assert reply["error"] == {"code": -32602, "message": "Bad ID"}
                            continue
                        expected = dict(MIXED, isError=(key == 27))
                        if key == 26 and app == "light" and params["name"] in NAMES:
                            del expected["structuredContent"]
                        assert reply["result"] == expected


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path, help="Trusted launcher directory")
    verify(parser.parse_args().folder)
    print("Images, summaries and errors verified across 12 menus.")
