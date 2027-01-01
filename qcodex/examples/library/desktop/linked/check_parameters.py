"""Exercise an optional compact launcher with a local MCP fixture and no live editor."""

import argparse
import copy
import json
import os
from pathlib import Path
import runpy
import subprocess
import sys
import tempfile


def check_schema(convert):
    bare = {"type": "object", "description": "Command inputs"}
    explicit = {**bare, "additionalProperties": True}
    constrained = [
        bare,
        {"type": "object", "properties": {}},
        {"type": "object", "additionalProperties": False},
        {"type": "object", "additionalProperties": {"type": "string"}},
        {"type": "object", "properties": {"width": {"type": "number"}}},
        {"type": "object", "maxProperties": 0},
        {"type": "object", "enum": [{"type": "object"}]},
        {"type": "object", "const": {"type": "object"}},
        {"type": "object", "default": {"type": "object"}},
        {"type": "object", "required": ["x"]},
        {"type": "object", "$ref": "#/$defs/point"},
        {"description": "An arbitrary JSON value"},
        {"type": ["object", "null"]},
        {"type": "number"},
        {},
        True,
        False,
    ]
    for schema in constrained:
        before = copy.deepcopy(schema)
        assert convert(schema) == before == schema

    def fixture(field):
        return {
            "type": "object",
            "required": ["params"],
            "properties": {
                "params": field,
                "steps": {
                    "type": "array",
                    "items": {"type": "object", "properties": {"args": field}},
                },
                "point": {"anyOf": [field, {"type": "null"}]},
                "paint": {"type": "array", "items": field},
                "alternative": {"oneOf": [field, {"type": "string"}]},
                "all": {"allOf": [field]},
                "metadata": {"type": "string", "examples": [bare]},
                **{f"fixed{i}": s for i, s in enumerate(constrained[1:])},
            },
            "additionalProperties": False,
        }

    original = fixture(bare)
    before = copy.deepcopy(original)
    expected = fixture(explicit)
    assert convert(original) == expected == convert(expected)
    assert original == before
    return original, expected


# The child echoes the exact tool arguments. A bridge that repairs or fills in
# a request would produce a different response, even with the right menu.
CHILD = """
import json, sys
tool = json.loads(sys.argv[1])
for line in sys.stdin:
    req = json.loads(line)
    if req["method"] == "tools/list":
        result = {"tools": [tool]}
    else:
        assert req["method"] == "tools/call"
        result = {"content": [{"type": "text", "text": json.dumps(req["params"])}]}
    print(json.dumps({"jsonrpc": "2.0", "id": req["id"], "result": result}), flush=True)
"""


def verify(folder):
    if not __debug__:
        raise RuntimeError("Run without -O")
    folder = folder.resolve(strict=True)
    bridge = folder / "craft_mcp.py"
    convert = runpy.run_path(str(bridge))["client_input_schema"]
    original, expected = check_schema(convert)
    tool = {
        "name": "example_command",
        "description": "Local test",
        "inputSchema": original,
        "outputSchema": original,
    }
    args = {"params": {"p0": [0, 0], "p1": [80, 50]}, "steps": [{"args": {"id": 0}}]}
    call = {"name": tool["name"], "arguments": args}
    turns = [{"id": i, "method": "tools/list"} for i in [1, 2]]
    turns.append({"id": 3, "method": "tools/call", "params": call})
    data = "".join(json.dumps({"jsonrpc": "2.0", **turn}) + "\n" for turn in turns)
    with tempfile.TemporaryDirectory() as work:
        for mode in ("examples", "plain", "full"):
            for extra in ([], ["--headless"]):
                command = [
                    sys.executable, "-IB", str(bridge), "cad", mode,
                    sys.executable, "-IB", "-c", CHILD, json.dumps(tool), *extra,
                ]
                run = subprocess.run(
                    command, cwd=work, input=data, capture_output=True, text=True,
                    check=True, timeout=10, env={"HOME": work, "PATH": os.defpath},
                )
                first, second, reply = map(json.loads, run.stdout.splitlines())
                assert [first["id"], second["id"], reply["id"]] == [1, 2, 3]
                assert first["result"] == second["result"] == {
                    "tools": [{**tool, "inputSchema": expected}]
                }
                assert json.loads(reply["result"]["content"][0]["text"]) == call


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path, help="Trusted launcher directory")
    verify(parser.parse_args().folder)
    print("Open parameters verified for six menus. Tool calls passed through unchanged.")
