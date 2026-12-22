"""Run with python3 test_deck_compact.py /path/to/deckcraft-cli."""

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
        "deck",
        "examples",
        cli,
        "mcp",
        "--headless",
        "--automation-read-root",
        folder,
        "--automation-write-root",
        folder,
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
            assert r["isError"] == fail, r
            return r["content"][0]

        rpc(
            "initialize",
            protocolVersion="2025-03-26",
            capabilities={},
            clientInfo={"name": "smoke", "version": "1"},
        )
        rpc("notifications/initialized")
        tools = rpc("tools/list")["tools"]
        assert len(tools) == 13
        call("list_commands", True)
        call(
            "create_presentation",
            True,
            title="Test",
            slides=[{"title": "Empty", "points": []}],
        )
        slides = [
            {"title": f"Section {n}", "points": ["First", "Second", "Third"]}
            for n in range(1, 5)
        ]
        state = json.loads(
            call("create_presentation", title="Test", slides=slides, theme="plum")[
                "text"
            ]
        )
        assert state["slides"] == 5
        assert call("render_slide", slide=1)["type"] == "image"
        info = json.loads(call("inspect_slide", index=1)["text"])
        shape = next(s for s in info["shapes"] if s.get("text") == "First")
        call("go_to_slide", index=0)
        call("inspect_slide", index=1, full=True)
        for tool, params in [
            ("set_text", {"id": shape["id"], "text": "Wrong"}),
            (
                "run_command",
                {"command": "text.set", "params": {"id": shape["id"], "text": "Wrong"}},
            ),
        ]:
            assert "No text changed" in call(tool, True, **params)["text"]
        call("go_to_slide", index=1)
        call("set_text", id=shape["id"], text="Revised")
        call(
            "create_presentation",
            True,
            title="Invalid",
            slides=[{"title": "Oops", "points": [""]}],
        )
        call("save_presentation", path="test.pptx")
        import xml.etree.ElementTree as ET
        import zipfile

        with zipfile.ZipFile(Path(folder) / "test.pptx") as z:
            assert "ppt/slides/slide6.xml" not in z.namelist()
            for i in range(1, 6):
                page = ET.fromstring(z.read(f"ppt/slides/slide{i}.xml"))
                content = [e.text for e in page.findall(".//{*}t")]
                assert ("Test" if i == 1 else f"Section {i - 1}") in content
                if i == 2:
                    assert "Revised" in content
        print("PASS: 13 tools, validation, creation, render, edit, PPTX readback")


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as folder:
        check_editor(sys.argv[1], folder)
