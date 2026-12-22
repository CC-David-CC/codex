"""Run with python3 test_word_compact.py /path/to/wordcraft-cli."""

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
        "word",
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
        assert len(tools) == 12
        call("create_document", True, paragraphs=[{"text": "invalid", "style": "bad"}])
        created = json.loads(
            call(
                "create_document",
                paragraphs=[
                    {"text": "Dogs", "style": "Title"},
                    {"text": "Care", "align": "justify"},
                ],
            )["text"]
        )
        assert created["paragraphs"] == 2
        doc = json.loads(call("new_document")["text"])["id"]
        call("type_text", doc=doc, text="Dogs\nCare\nDaily walks.")
        call(
            "format_paragraphs",
            True,
            doc=doc,
            paragraphs=[
                {"index": 0, "style": "Title"},
                {"index": 4, "style": "Normal"},
            ],
        )
        assert (
            json.loads(call("inspect_document", doc=doc)["text"])["blocks"][0]["style"]
            == "Normal"
        )
        call("list_commands", True)
        for _ in range(2):
            call(
                "format_paragraphs",
                doc=doc,
                paragraphs=[
                    {"index": 0, "style": "Title", "align": "center"},
                    {"index": 1, "style": "Heading 1"},
                ],
            )
        assert call("render_page", doc=doc)["type"] == "image"
        call("save_document", doc=doc, path="dogs.docx")
        saved = json.loads(
            subprocess.check_output([cli, "inspect", Path(folder) / "dogs.docx"])
        )
        assert [(b["text"], b["style"]) for b in saved["blocks"]] == [
            ("Dogs", "Title"),
            ("Care", "Heading1"),
            ("Daily walks.", "Normal"),
        ]
        assert saved["blocks"][0]["props"]["align"] == "center"
        print(
            "PASS: 12 tools, validation, paragraphs, repeated styles, render, DOCX readback"
        )


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as folder:
        check_editor(sys.argv[1], folder)
