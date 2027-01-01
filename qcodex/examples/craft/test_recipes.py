"""Replay the per-app menu examples against installed headless CLIs in temporary folders."""

import json
import os
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path
from xml.etree import ElementTree

HERE = Path(__file__).resolve().parent


def run(app, cli, folder, mode, steps, expected):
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
        actual = {
            t["name"]: t["description"].count("Example (adapt paths") for t in menu
        }
        assert sum(actual.values()) == (len(expected) if mode == "examples" else 0)
        if mode == "examples":
            for target in expected:
                assert actual[target] == expected.count(target)
        if mode == "plain":
            return menu
        values = {"read_folder": folder, "write_folder": folder} if app == "pdf" else {}
        output = next(
            (a["path"].split("/")[-1] for n, a in steps if n in ("save", "doc_save")),
            None,
        )
        workbook = None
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
            if app == "grid":
                if name in ("open_workbook", "new_workbook"):
                    workbook = json.loads(first["text"])
                elif name == "list_windows":
                    windows = json.loads(first["text"])
                    if "doc" in workbook:
                        docs = {w["doc"] for w in windows if w["doc"] == workbook["doc"]}
                    else:
                        docs = {
                            w["doc"]
                            for w in windows
                            if w["index"] == workbook["index"]
                            and w["title"] == workbook.get("title", w["title"])
                        }
                    assert len(docs) == 1, (workbook, windows)
                    values["doc"] = docs.pop()
                    assert type(values["doc"]) is int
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
                    expected_volume = {
                        "spacer.sc": 2010.62,
                        "plate.sc": 5748.67,
                        "taller.sc": 3216.99,
                        "edges.sc": 2978.56,
                        "angle.sc": 4500,
                        "profile.sc": 1500,
                    }[output]
                    assert data["body_count"] == 1 and data["bodies"][0]["closed"]
                    assert abs(data["total"]["volume_mm3"] - expected_volume) < 0.01, (
                        data
                    )
                if name == "get_cell":
                    assert (
                        data["value"]
                        == {
                            "B4": 60,
                            "B2": 13,
                            "E1": 6,
                            "B5": 65,
                            "D3": 30,
                            "D5": 45,
                            "D7": 5,
                        }[data["cell"]]
                    ), data
        if app == "pdf":
            assert values["pages"] == (2 if output else 1)
            if output in ("filled.pdf", "birthday.pdf", "corrected.pdf", "clinic.pdf"):
                fields = rpc(
                    "tools/call",
                    name="tool_call",
                    arguments={
                        "name": "form_fields",
                        "arguments": {"doc": values["doc"]},
                    },
                )
                data = json.loads(fields["content"][0]["text"])["fields"]
                assert not any(f["read_only"] for f in data)
                assert {f["name"]: f["value"] for f in data} == {
                    **({"Vet": "Lee"} if output == "clinic.pdf" else {}),
                    "Pet": "Nova" if output == "corrected.pdf" else "Milo",
                    "Age": "5" if output == "birthday.pdf" else "4",
                }
        return menu


def check_word_examples(folder):
    with zipfile.ZipFile(folder / "packing.docx") as z:
        body = ElementTree.fromstring(z.read("word/document.xml")).find("{*}body")
        assert ["".join(p.itertext()) for p in body.findall("{*}p")] == [
            "Field notes",
            "Bring maps.",
        ]
    with zipfile.ZipFile(folder / "list.docx") as z:
        body = ElementTree.fromstring(z.read("word/document.xml")).find("{*}body")
        paragraphs = body.findall("{*}p")
        assert ["".join(p.itertext()) for p in paragraphs] == [
            "Buy",
            "Tea",
            "Milk",
            "Pay",
        ]

        def value(node):
            return next(iter(node.attrib.values())) if node is not None else "0"

        ids = [value(p.find(".//{*}numId")) for p in paragraphs]
        levels = [value(p.find(".//{*}ilvl")) for p in paragraphs]
        assert levels == ["0", "1", "1", "0"]
        assert ids[0] == ids[3] and ids[1] == ids[2] and ids[0] != ids[1]
        numbering = ElementTree.fromstring(z.read("word/numbering.xml"))
        mapping = {
            value(n): value(n.find("{*}abstractNumId"))
            for n in numbering.findall("{*}num")
        }
        formats = {
            (value(n), value(level)): value(level.find("{*}numFmt"))
            for n in numbering.findall("{*}abstractNum")
            for level in n.findall("{*}lvl")
        }
        assert formats[mapping[ids[0]], "0"] == "decimal"
        assert formats[mapping[ids[1]], "1"] == "bullet"
    with zipfile.ZipFile(folder / "between.docx") as z:
        body = ElementTree.fromstring(z.read("word/document.xml")).find("{*}body")
        assert ["".join(n.itertext()) for n in body if list(n.itertext())] == [
            "Field notes",
            "AB12",
            "Bring water.",
        ]
    with zipfile.ZipFile(folder / "pages.docx") as z:
        assert b"Brief" in z.read("word/header1.xml")
        footer = z.read("word/footer1.xml")
        assert b"Draft" in footer and footer.count(b"PAGE") == 1


def check_deck_examples(folder, recipes):
    for recipe in recipes:
        active = None
        for tool, args in recipe["steps"]:
            command = args.get("command", "")
            if tool in (
                "open_presentation",
                "add_slide",
                "create_presentation",
            ) or command.startswith(("slide.", "file.")):
                active = None
            if tool == "go_to_slide":
                active = args["index"]
            if tool == "inspect_slide" and args.get("index", active) != active:
                active = None
            if tool == "set_text" or command.startswith(
                ("insert.", "text.", "chart.", "shape.")
            ):
                assert active is not None, (
                    f"Activate the slide before {command or tool}"
                )
            if tool != "save_presentation":
                continue
            filename = args["path"]
            with zipfile.ZipFile(folder / filename) as z:
                names = [
                    k
                    for k in z.namelist()
                    if k.startswith("ppt/slides/slide") and k.endswith(".xml")
                ]
                if filename == "repair.pptx":
                    assert len(names) == 2
                    first, second = [
                        list(
                            ElementTree.fromstring(
                                z.read(f"ppt/slides/slide{i}.xml")
                            ).itertext()
                        )
                        for i in (1, 2)
                    ]
                    assert "Gardens" in first and "Log pH" not in first
                    assert (
                        "Planning" in second
                        and "Check soil" in second
                        and "Log pH" in second
                        and "Record soil results" not in second
                    )
                if filename == "revised.pptx":
                    assert len(names) == 3
                    for i, title in enumerate(["Planning", "Gardens", "Gardens"], 1):
                        assert title in list(
                            ElementTree.fromstring(
                                z.read(f"ppt/slides/slide{i}.xml")
                            ).itertext()
                        )
                if filename == "plan.pptx":
                    assert len(names) == 2
                    for i, body in enumerate(
                        ["The soil is dry.", "Install drip irrigation."], 1
                    ):
                        slide = ElementTree.fromstring(
                            z.read(f"ppt/slides/slide{i}.xml")
                        )
                        assert body in list(slide.itertext())
                if filename == "season.pptx":
                    assert len(names) == 3
                    for i, title in enumerate(["Gardens", "Planning", "Planting"], 1):
                        slide = ElementTree.fromstring(
                            z.read(f"ppt/slides/slide{i}.xml")
                        )
                        assert title in list(slide.itertext())
                    assert "Sow seeds in spring" in list(slide.itertext())
                if filename == "record.pptx":
                    second = list(
                        ElementTree.fromstring(
                            z.read("ppt/slides/slide2.xml")
                        ).itertext()
                    )
                    assert (
                        "Check soil" in second
                        and "Record soil results" in second
                        and "Plan irrigation" in second
                    )
                if filename == "soil.pptx":
                    assert len(names) == 2
                    first, second = [
                        list(
                            ElementTree.fromstring(
                                z.read(f"ppt/slides/slide{i}.xml")
                            ).itertext()
                        )
                        for i in (1, 2)
                    ]
                    assert "Gardens" in first and "Check soil" not in first
                    assert "Check soil" in second and "Plan irrigation" in second
                if filename == "garden.pptx":
                    assert len(names) == 2
                if filename in ("offers.pptx", "sales.pptx", "site.pptx"):
                    assert len(names) == 1
                slide = ElementTree.fromstring(z.read(names[0]))
                if filename == "offers.pptx":
                    boxes = {}
                    for shape in slide.findall(".//{*}sp"):
                        first = shape.find(".//{*}t")
                        if first is not None and first.text in ("Small", "Large"):
                            boxes[first.text] = int(shape.find(".//{*}off").get("x"))
                    assert boxes["Small"] < boxes["Large"]
                if filename == "sales.pptx":
                    chart = ElementTree.fromstring(z.read("ppt/charts/chart1.xml"))
                    assert chart.find(".//{*}barDir").get("val") == "col"
                    assert [
                        float(e.text) for e in chart.findall(".//{*}val//{*}v")
                    ] == [5, 9]
                if filename == "site.pptx":
                    assert slide.find(".//{*}pic") is not None
                    assert "East entrance" in list(slide.itertext())


def check_grid_examples(folder):
    for filename, totals in [
        ("estimate.xlsx", (24, 39, 11)),
        ("repriced.xlsx", (30, 45, 5)),
    ]:
        with zipfile.ZipFile(folder / filename) as z:
            xml = ElementTree.fromstring(z.read("xl/worksheets/sheet1.xml"))
            for row, (formula, expected) in {
                3: ("B3*C3", totals[0]),
                4: ("B4*C4", 15),
                5: ("SUM(D3:D4)", totals[1]),
                7: ("D6-D5", totals[2]),
            }.items():
                cell = xml.find(f".//{{*}}c[@r='D{row}']")
                assert cell.find("{*}f").text == formula
                assert float(cell.find("{*}v").text) == expected
    for file, sheet, cell, expected in [
        ("budget", 1, "B4", 60),
        ("tabs", 2, "B2", 13),
        ("rates", 1, "E1", 6),
        ("added", 1, "B5", 65),
    ]:
        with zipfile.ZipFile(folder / (file + ".xlsx")) as z:
            xml = ElementTree.fromstring(z.read(f"xl/worksheets/sheet{sheet}.xml"))
            target = xml.find(f".//{{*}}c[@r='{cell}']")
            assert (
                target.find("{*}f").text and float(target.find("{*}v").text) == expected
            )
    with zipfile.ZipFile(folder / "rules.xlsx") as z:
        xml = ElementTree.fromstring(z.read("xl/worksheets/sheet1.xml"))
        rule = xml.find("{*}conditionalFormatting")
        assert rule.get("sqref") == "B1:B3" and rule[0].get("operator") == "greaterThan"
        assert (
            float(rule[0][0].text) == 5 and b"00FF00" in z.read("xl/styles.xml").upper()
        )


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
        for app, recipes in json.loads((HERE / "recipes.json").read_text()).items():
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
            # ui_open belongs to the desktop menu. A headless server has no window.
            if app == "pdf":
                recipes = [r for r in recipes if r["tool"] != "ui_open"]
            targets = [r["tool"] for r in recipes]
            plain = run(app, cli, folder, "plain", [], targets)
            for recipe in recipes:
                if app == "deck" and recipe["tool"] == "agent_folders":
                    subprocess.run(
                        [
                            cli,
                            "render",
                            folder / "garden.pptx",
                            "--scale",
                            "0.5",
                            folder / "image.png",
                        ],
                        check=True,
                    )
                if app == "pdf" and any(
                    a.get("path") == "$read_folder/form.pdf" for n, a in recipe["steps"]
                ):
                    setup = [["doc_open", {"path": "$read_folder/input.pdf"}]]
                    for y, field in [(180, "Pet"), (240, "Age")]:
                        setup.append(
                            [
                                "tool_call",
                                {
                                    "name": "form_add_field",
                                    "arguments": {
                                        "doc": "$doc",
                                        "page": 1,
                                        "type": "text",
                                        "name": field,
                                        "rect": [75, y, 205, y + 24],
                                    },
                                },
                            ]
                        )
                    setup.append(
                        ["doc_save", {"doc": "$doc", "path": "$write_folder/form.pdf"}]
                    )
                    run(app, cli, folder, "examples", setup, targets)
                menu = run(app, cli, folder, "examples", recipe["steps"], targets)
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
            if app == "grid":
                check_grid_examples(folder)
            if app == "deck":
                check_deck_examples(folder, recipes)
            if app == "word" and "execute" in targets:
                check_word_examples(folder)
                with zipfile.ZipFile(folder / "prices.docx") as z:
                    body = ElementTree.fromstring(z.read("word/document.xml")).find(
                        "{*}body"
                    )
                    assert (
                        body[0].tag.endswith("}p")
                        and "".join(body[0].itertext()) == "Prices"
                    )
                    assert body[1].tag.endswith("}tbl")
                    assert list(body[1].itertext()) == ["Item", "Cost", "Tea", "3"]
            print(
                app,
                len(recipes),
                "examples,",
                len(menu),
                "tools,",
                delta,
                "example bytes, PASS",
            )


if __name__ == "__main__":
    main()
