"""Replay the five menu examples against installed headless CLIs in temporary folders."""

import json
import os
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent


def run(app, cli, folder, mode, steps):
    args = [
        sys.executable,
        "-I",
        str(HERE / "craft_mcp.py"),
        app,
        mode,
        cli,
        "mcp",
        "--headless",
    ]
    if app == "pdf":
        args.append("--compact")
    if app == "solid":
        args.extend(["--allow-path", str(folder), "--require-allow-path"])
    else:
        args.extend(
            [
                "--automation-read-root",
                str(folder),
                "--automation-write-root",
                str(folder),
            ]
        )
    with subprocess.Popen(args, stdin=-1, stdout=-1, text=True) as child:

        def rpc(method, **params):
            request = {"jsonrpc": "2.0", "method": method, "params": params}
            if method != "notifications/initialized":
                request["id"] = 1
            print(json.dumps(request), file=child.stdin, flush=True)
            if "id" in request:
                response = json.loads(child.stdout.readline())
                assert "result" in response, (params, response)
                return response["result"]

        rpc(
            "initialize",
            protocolVersion="2025-03-26",
            capabilities={},
            clientInfo={"name": "recipes", "version": "1"},
        )
        rpc("notifications/initialized")
        menu = rpc("tools/list")["tools"]
        assert menu == rpc("tools/list")["tools"]
        examples = [t for t in menu if "Example (adapt paths" in t["description"]]
        assert len(examples) == int(mode == "examples")
        if mode == "plain":
            return menu
        values = {"read_folder": folder, "write_folder": folder} if app == "pdf" else {}
        for name, args in steps:
            raw = json.dumps(args)
            for k, v in values.items():
                if k == "doc":
                    raw = raw.replace('"$doc"', json.dumps(v))
                else:
                    raw = raw.replace("$" + k, str(v))
            result = rpc("tools/call", name=name, arguments=json.loads(raw))
            assert not result.get("isError"), (app, name, result)
            first = result["content"][0]
            if name.startswith("render_"):
                assert first["type"] == "image" and first["data"]
            if name in (
                "agent_folders",
                "doc_open",
                "create_document",
                "measure",
                "get_cell",
            ):
                data = json.loads(first["text"])
                values.update(data)
                if name == "measure":
                    assert abs(data["total"]["volume_mm3"] - 2010.62) < 0.01
                if name == "get_cell":
                    assert "60" in first["text"], data
        if app == "pdf":
            assert values["pages"] == 1
        return menu


def main():
    path = (
        Path(sys.argv[1])
        if len(sys.argv) > 1
        else Path(os.getenv("XDG_DATA_HOME", Path.home() / ".local/share"))
        / "qcodex/craft-example/profiles.json"
    )
    profiles = json.loads(path.read_text())
    with tempfile.TemporaryDirectory() as tmp:
        folder = Path(tmp)
        for app, steps in json.loads((HERE / "recipes.json").read_text()).items():
            cli = profiles[app + "craft"]["command"]
            if app == "pdf":
                subprocess.run(
                    [
                        profiles["deckcraft"]["command"],
                        "convert",
                        folder / "garden.pptx",
                        folder / "input.pdf",
                    ],
                    check=True,
                )
            plain = run(app, cli, folder, "plain", steps)
            menu = run(app, cli, folder, "examples", steps)
            delta = 0
            for a, b in zip(plain, menu, strict=True):
                delta += len(b["description"].encode()) - len(a["description"].encode())
                assert b["description"].startswith(a["description"])
                assert a == dict(b, description=a["description"])
            output = (
                folder
                / {
                    "word": "notes.docx",
                    "deck": "garden.pptx",
                    "solid": "spacer.sc",
                    "grid": "budget.xlsx",
                    "pdf": "copy.pdf",
                }[app]
            )
            assert output.stat().st_size > 0
            if app != "pdf":
                with zipfile.ZipFile(output) as archive:
                    assert archive.testzip() is None
            print(app, len(menu), "tools,", delta, "example bytes, PASS")


if __name__ == "__main__":
    main()
