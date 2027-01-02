"""Test guide selection, persistence and the localhost boundary in a disposable profile."""

import copy
import http.client
import io
import json
import os
import tempfile
import threading
import tomllib
import unittest
from pathlib import Path
from unittest.mock import patch
from zipfile import ZipFile

import guide_manager as manager
import prepare
import public_guides as guides


class GuideTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.temp = Path(temp.name)
        env = patch.dict(
            os.environ,
            {
                "XDG_CONFIG_HOME": temp.name,
                "XDG_DATA_HOME": temp.name,
                "CODEX_HOME": str(self.temp / "codex"),
            },
        )
        env.start()
        self.addCleanup(env.stop)
        os.environ.pop("QCODEX_GUIDE", None)
        self.items = guides.catalog()
        self.profile = guides.defaults(self.items)

    def guide(self, server):
        args = guides.launch_options(server, ["exec"])
        self.assertEqual(args[0], "-c")
        return tomllib.loads(args[1])["developer_instructions"]

    def save(self, data):
        guides.save(json.dumps(data).encode(), self.items)

    def test_pdf_import_guidance_is_scoped_to_the_cad_profile(self):
        text = self.guide("cadcraft")
        self.assertIn('new_drawing({"metric":true})', text)
        self.assertIn('"command":"pdfimport"', text)
        self.assertIn("INSUNITS", text)
        self.assertIn('1:2 plot needs "scale":2', text)
        self.assertIn("scale 1, uncalibrated", text)
        self.assertIn('"command":"dist"', text)
        self.assertIn("absolute dx and dy", text)
        self.assertIn('"command":"measuregeom"', text)
        self.assertIn('"mode":"radius"', text)
        self.assertIn("Report diameter directly", text)
        self.assertIn("image-only scan", text)
        self.assertNotIn("pdfimport", self.guide("pdfcraft"))
        self.profile["selection"]["CADCraft"] = None
        self.save(self.profile)
        self.assertEqual(guides.launch_options("cadcraft", []), [])

    def test_solid_drawing_guidance_stays_with_solidcraft(self):
        solid = self.guide("solidcraft")
        self.assertIn("import_dxf", solid)
        self.assertIn("label_offset", solid)
        self.assertIn("curve_offset", solid)
        self.assertIn("document.activate", solid)
        self.assertIn("document_id", solid)
        self.assertIn("inspect.section.measure", solid)
        self.assertIn("render.preflight", solid)
        self.assertNotIn("import_dxf", self.guide("cadcraft"))
        self.assertNotIn("label_offset", self.guide("wordcraft"))

    def test_existing_design_inspections_are_addressed_and_read_only(self):
        solid = self.guide("solidcraft")
        self.assertIn('inspect_design({"document":"ID"', solid)
        self.assertIn("timeline warnings", solid)
        self.assertIn("saved body", solid)
        self.assertIn("Earlier edits leave the visible saved body unchanged", solid)
        self.assertIn("Use Rebuilt Body", solid)
        self.assertIn("bbox_size_mm_xyz", solid)
        self.assertIn("timeline.use_rebuilt", solid)
        self.assertIn("a different point", solid)
        self.assertIn("original pick was the midpoint", solid)
        self.assertIn("With multiple inputs pass the matching document_id", solid)
        self.assertIn("Leave files and history untouched during review", solid)
        self.assertNotIn("In both workflows omit document", solid)
        self.assertIn("Repeating the old pick can keep the stale name", solid)
        self.assertIn("Never interpolate a curved edge", solid)
        self.assertIn("A review alone never authorizes a repair", solid)
        self.assertNotIn("timeline warnings", self.guide("cadcraft"))

    def test_drawing_workflow_is_opt_in_by_tool_selection(self):
        def joint(*servers):
            return guides.workflow_options(servers, ["exec"])

        args = joint("solidcraft", "cadcraft")
        self.assertEqual(args, joint("cadcraft", "solidcraft"))
        self.assertEqual(args[0], "-c")
        text = tomllib.loads(args[1])["developer_instructions"]
        self.assertEqual(text, guides.DRAWING_GUIDE)
        for word in (
            "pdfimport",
            "INSUNITS",
            "measuregeom",
            "Report diameter directly",
            "Test availability by calling pdfimport",
            "import_dxf",
            "label_offset",
            "curve_offset",
            "scale",
            "hatch",
        ):
            self.assertIn(word, text)
        # Avoid example filenames that could replace the user's source path.
        for suffix in (".pdf", ".dxf", ".sc"):
            self.assertNotIn(suffix + '"', text.lower())
        for apps in (
            (),
            ("wordcraft", "cadcraft"),
            ("cadcraft", "cadcraft"),
            ("cadcraft", "solidcraft", "wordcraft"),
        ):
            self.assertFalse(joint(*apps))
        self.assertEqual(joint("cadcraft"), guides.launch_options("cadcraft", ["exec"]))

    def test_joint_workflow_respects_opt_out_and_existing_instructions(self):
        apps = ["cadcraft", "solidcraft"]
        for cmd in ("login", "doctor", "mcp", "resume", "fork", "--help"):
            self.assertFalse(guides.workflow_options(apps, [cmd]))
        for item in ("off", "solidcraft.orbit"):
            with patch.dict(os.environ, {"QCODEX_GUIDE": item}):
                self.assertFalse(guides.workflow_options(apps, ["exec"]))
        for arg in ("developer_instructions", "model_instructions_file"):
            self.assertFalse(
                guides.workflow_options(apps, ["exec", "-c", arg + '="mine"'])
            )
        for app in ("CADCraft", "SolidCraft"):
            profile = copy.deepcopy(self.profile)
            profile["selection"][app] = None
            self.save(profile)
            self.assertFalse(guides.workflow_options(apps, ["exec"]))

    def test_pdf_size_guard_matches_the_installed_guide_and_export(self):
        legacy = prepare.ui_assets(checked_pdf=False)
        checked = prepare.ui_assets(checked_pdf=True)
        self.assertEqual(
            {k for k in legacy if legacy[k] != checked[k]},
            {"workshops.json", "Guides.zip", "catalog.js", "SHA256SUMS"},
        )
        self.assertNotIn("printedScale", self.guide("cadcraft"))
        with patch.object(guides, "SITE", self.temp):
            for name in ("records.json", "workshops.json", "SHA256SUMS"):
                (self.temp / name).write_bytes(checked[name])
            self.assertEqual(
                manager.files()["SHA256SUMS"], prepare.sha(checked["SHA256SUMS"])
            )
            practice = json.loads(checked["workshops.json"])
            single = self.guide("cadcraft")
            args = guides.workflow_options(("cadcraft", "solidcraft"), ["exec"])
            pair = tomllib.loads(args[1])["developer_instructions"]
            self.assertEqual(pair, practice["paired"])
            reopen = pair.split("4. Call CADCraft save", 1)[1].split("5. If", 1)[0]
            self.assertIn("inspect_drawing({})", reopen)
            self.assertIn("find_text", reopen)
            self.assertIn("continue directly with import_dxf", reopen)
            self.assertTrue(single.endswith(practice["notes"]["cadcraft"]))
            for text in (single, pair):
                self.assertIn('"printedScale":"1:2"', text)
                self.assertIn('"expectedSizeMm":[120,60]', text)
                self.assertIn("verifiedSizeMm", text)
                self.assertNotIn("requires scale 2", text)
            self.assertNotIn("printedScale", self.guide("solidcraft"))
            with ZipFile(io.BytesIO(checked["Guides.zip"])) as z:
                self.assertEqual(z.read("workshops.json"), checked["workshops.json"])
                self.assertEqual(
                    z.read("desktop/cadcraft.starter.txt"), single.encode()
                )
                self.assertEqual(
                    z.read("desktop/cadcraft-solidcraft.txt"), pair.encode()
                )
            with patch.dict(os.environ, {"QCODEX_GUIDE": "off"}):
                self.assertFalse(
                    guides.workflow_options(("cadcraft", "solidcraft"), [])
                )
            (self.temp / "workshops.json").write_bytes(
                checked["workshops.json"].replace(b"printedScale", b"untrusted")
            )
            self.assertNotIn("untrusted", self.guide("cadcraft"))
            self.assertNotIn("printedScale", self.guide("cadcraft"))

    def test_workshop_selection_keeps_exact_instructions_and_user_choice(self):
        self.assertEqual(len(self.items), 26)
        original = self.profile["selection"]["SolidCraft"]
        self.assertEqual(original["id"], "solidcraft.starter")
        for key in guides.WORKSHOP_GUIDES:
            with self.subTest(key=key):
                entry = self.items[key]
                with patch.dict(os.environ, {"QCODEX_GUIDE": key}):
                    self.assertEqual(self.guide("solidcraft"), entry["guide"])
                    self.assertEqual(
                        guides.launch_options("solidcraft", ["resume"]), []
                    )
                    self.assertEqual(
                        guides.launch_options(
                            "solidcraft", ["-c", 'developer_instructions="custom"']
                        ),
                        [],
                    )
                    self.assertEqual(guides.launch_options("cadcraft", []), [])
                    self.assertEqual(
                        guides.workflow_options(["solidcraft", "cadcraft"], []), []
                    )
                self.assertEqual(guides.load(self.items), self.profile)
                self.profile["selection"]["SolidCraft"] = guides.reference(entry)
                self.save(self.profile)
                self.assertEqual(self.guide("solidcraft"), entry["guide"])
                self.assertEqual(guides.load(self.items), self.profile)
                self.assertEqual(
                    tomllib.loads(
                        guides.workflow_options(["solidcraft", "cadcraft"], [])[1]
                    )["developer_instructions"],
                    guides.DRAWING_GUIDE,
                )
                with patch.dict(os.environ, {"QCODEX_GUIDE": "off"}):
                    self.assertEqual(guides.launch_options("solidcraft", []), [])
                self.profile["selection"]["SolidCraft"] = original
                self.save(self.profile)

    def test_workshop_text_must_match_the_release(self):
        (self.temp / "records.json").write_bytes(
            (guides.SITE / "records.json").read_bytes()
        )
        (self.temp / "guides").mkdir()
        bad_path = self.temp / "guides/solidcraft.atlas.txt"
        bad_path.write_text("untrusted", encoding="utf-8")
        with patch.object(guides, "SITE", self.temp):
            with self.assertRaisesRegex(ValueError, "solidcraft.atlas"):
                guides.catalog()
            with patch.dict(os.environ, {"QCODEX_GUIDE": "solidcraft.atlas"}):
                self.assertEqual(guides.launch_options("solidcraft", []), [])
                bad_path.unlink()
                self.assertEqual(guides.launch_options("solidcraft", []), [])

    def test_solidcraft_example_versions_do_not_identify_the_running_app(self):
        previous = "You are working in SolidCraft 0.77.0 on the desktop through QCodex."
        current = "You are working in SolidCraft on the desktop through QCodex."
        for name in ("starter", "dawn", "orbit", "tide", "fold"):
            key = "solidcraft." + name
            with self.subTest(key=key), patch.dict(os.environ, {"QCODEX_GUIDE": key}):
                record = self.items[key]
                self.assertTrue(record["guide"].startswith(previous + "\n"))
                options = guides.workflow_options(["solidcraft"], ["exec"])
                prompt = tomllib.loads(options[1])["developer_instructions"]
                self.assertNotIn(previous, prompt)
                self.assertEqual(record["release"], "0.77.0")
                self.assertNotIn(record["release"], prompt)
                self.assertEqual(
                    prompt,
                    current + record["guide"][len(previous):] + "\n"
                    + guides.NATIVE_HINTS["solidcraft"]
                    + ("\n" + guides.STARTER_TIPS["solidcraft"] if name == "starter" else ""),
                )
                self.assertEqual(guides.catalog()[key], record)
        self.assertEqual(guides.load(self.items), self.profile)

    def test_examples_keep_the_users_target_and_values(self):
        checks = {
            "gridcraft": ("list_windows", "never use index", "alreadyOpen", "save_workbook"),
            "photocraft": ("flipCanvasVertical", "flipCanvasHorizontal"),
            "anicraft": ("frame count", "last frame", "motion", "95", "96"),
            "designcraft": ("$0.story", "UTF-8", "completed", "get_story", "SUBTITLE size", '"size":26'),
            "materialcraft": ('"connectFrom":{"node":', "session_inspect", "both dimensions"),
            "texturecraft": ('"viewport":[480,360]', "[240,180]", "stamps", "viewport_screenshot"),
            "deckcraft": ("slide count", "cover", "set_text", "inspect_slide", "Blank"),
            "wordcraft": ("create_document", "paragraphs", "selected"),
            "soundcraft": ("track.new", "track names"),
            "effectcraft": ("layer.newText", "add_keyframe"),
            "solidcraft": ("requested dimensions", "volume_mm3"),
        }
        for server, terms in checks.items():
            with self.subTest(server=server):
                key = server + ".starter"
                record = self.items[key]
                with patch.dict(os.environ, {"QCODEX_GUIDE": key}):
                    prompt = self.guide(server)
                    for word in terms:
                        self.assertIn(word, prompt)
                    if server == "gridcraft":
                        self.assertNotIn("omit doc", prompt)
                        self.assertIn("returned doc", prompt)
                        self.assertIn("before saving", prompt)
                    self.assertEqual(guides.catalog()[key], record)
                    self.assertEqual(guides.launch_options(server, ["resume"]), [])
                if server != "gridcraft":
                    self.assertNotIn("never use index", prompt)
                with patch.dict(os.environ, {"QCODEX_GUIDE": "off"}):
                    self.assertEqual(guides.launch_options(server, ["exec"]), [])
        self.assertEqual(guides.load(self.items), self.profile)

    def test_compact_launch_uses_only_tools_in_both_editor_modes(self):
        expected = {
            "wordcraft": [
                "create_document", "inspect_document", "save_document",
                "render_page", "open_document",
            ],
            "deckcraft": [
                "create_presentation", "inspect_document", "save_presentation",
                "render_slide", "open_presentation", "go_to_slide", "inspect_slide",
            ],
            "gridcraft": [
                "agent_folders", "new_workbook", "list_windows", "write_range",
                "get_cell", "save_workbook", "open_workbook", "inspect_workbook",
            ],
            "pdfcraft": ["doc_open", "tool_call", "doc_inspect", "text_extract"],
            "photocraft": [
                "agent_folders", "doc_open", "command_run", "doc_export",
                "doc_save", "doc_inspect",
            ],
        }
        for app, tools in expected.items():
            with self.subTest(app=app):
                key = app + ".starter"
                original = self.items[key]["guide"]
                text = self.guide(app)
                self.assertIn("Tools for this desktop example\n" + ", ".join(tools) + "\n", text)
                self.assertNotIn("Tools used in the linked example", text)
                self.assertEqual(guides.catalog()[key]["guide"], original)
                self.assertIn("Tools used in the linked example", original)

    def test_local_view_uses_the_actual_launch_text(self):
        source = (guides.SITE / "workshops.js").read_bytes()
        local = manager.workshop_script(source, self.items).decode()
        marker = "const desktopGuides = "
        self.assertNotIn(marker.encode(), source)
        records, _ = json.JSONDecoder().raw_decode(local.split(marker, 1)[1])
        self.assertEqual(set(records), set(self.items))
        for key, item in self.items.items():
            with self.subTest(key=key):
                with patch.dict(os.environ, {"QCODEX_GUIDE": key}):
                    self.assertEqual(records[key], self.guide(item["app"].lower()))
        self.assertIn("Copy desktop text", (guides.SITE / "app.js").read_text())
        self.assertIn("public guide", local)
        self.assertIn("return desktopGuides[profile.id]", local)
        for checked in (False, True):
            files = prepare.ui_assets(checked_pdf=checked)
            script = files["catalog.js"].decode().splitlines()[2]
            published = json.loads(script.split("=", 1)[1][:-1])["desktopGuides"]
            with ZipFile(io.BytesIO(files["Guides.zip"])) as archive:
                for key, entry in self.items.items():
                    with self.subTest(key=key, checked=checked):
                        expected = guides.desktop_text(
                            entry, notes=json.loads(files["workshops.json"])["notes"]
                        )
                        self.assertEqual(published[key], expected)
                        self.assertEqual(archive.read("desktop/" + key + ".txt").decode(), expected)
                        self.assertEqual(archive.read("guides/" + key + ".txt").decode(), entry["guide"])
        self.assertEqual(guides.load(self.items), self.profile)

    def test_a_queued_close_leaves_the_new_guide_active(self):
        source = (guides.SITE / "app.js").read_bytes()
        handler = b"$('detail').addEventListener('close',()=>{"
        guarded = handler + b"if($('detail').open)return;current=null;"
        legacy = source.replace(guarded, handler + b"current=null;")
        fixed = legacy.replace(handler + b"current=null;", guarded)
        self.assertNotEqual(legacy, fixed)
        for template in (legacy, fixed):
            script = manager.app_script(template, self.profile)
            self.assertEqual(script.count(guarded), 1)
            self.assertNotIn(handler + b"current=null;", script)

    def test_linked_view_adds_steps_without_changing_any_portable_file(self):
        original = manager.practice_files()
        self.assertEqual(manager.linked_practice({}), {})
        extra = manager.linked_practice(original)
        self.assertEqual(len(original), 54)
        self.assertEqual(set(extra) - set(original), {"practice/linked.html", "practice/steps.js"})
        for path, blob in original.items():
            self.assertEqual(extra[path], blob)
        self.assertEqual(manager.practice_page(extra), "practice/linked.html")
        self.assertEqual(extra["practice/steps.js"], manager.LINKED_STEPS.read_bytes())
        self.assertEqual(
            extra["practice/linked.html"].replace(b'\n  <script src="steps.js" defer></script>', b""),
            original["practice/index.html"],
        )
        source = (guides.SITE / "app.js").read_bytes()
        script = manager.app_script(source, self.profile, practice=extra)
        self.assertIn(b'href="practice/linked.html#', script)
        self.assertNotIn(b'href="practice/index.html#', script)

    def test_steps_are_optional_and_hash_checked(self):
        pack = manager.practice_files()
        asset = self.temp / "linked_steps.js"
        with patch.object(manager, "LINKED_STEPS", asset):
            self.assertEqual(manager.linked_practice(pack), pack)
            asset.write_bytes(b"unexpected")
            self.assertEqual(manager.linked_practice(pack), pack)
            self.assertEqual(manager.practice_page(pack), "practice/index.html")
            with patch.object(prepare, "LINKED_STEPS", asset):
                with self.assertRaisesRegex(ValueError, "tool steps"):
                    prepare.prepare()
            asset.write_bytes(b"x" * 65537)
            self.assertEqual(manager.linked_practice(pack), pack)

    def test_linked_steps_cover_both_requests_in_every_editor(self):
        text = manager.LINKED_STEPS.read_text(encoding="utf-8")
        data, _ = json.JSONDecoder().raw_decode(text.split("const guides = ", 1)[1])
        files = manager.practice_files()
        apps = {p.split("/")[2] for p in files if p.startswith("practice/files/")}
        self.assertEqual(data.keys(), apps)
        self.assertEqual(len(apps), 17)
        total = 0
        for app, variants in data.items():
            self.assertEqual(variants.keys(), {"first", "change"})
            self.assertNotEqual(variants["first"], variants["change"])
            for lines in variants.values():
                intro, body, finish = "\n".join(lines).split("\n\n")
                calls = body.splitlines()
                self.assertIn(f" {len(calls)} tool calls", intro)
                parsed = []
                for index, line in enumerate(calls, 1):
                    position, name, params = line.split(" ", 2)
                    self.assertEqual(position, f"{index}.")
                    self.assertRegex(name, r"^[a-z][a-z_0-9]*$")
                    arguments = json.loads(params)
                    self.assertIsInstance(arguments, dict)
                    parsed.append((name, arguments))
                if app == "gridcraft":
                    self.assertEqual([name for name, _ in parsed], [
                        "new_workbook", "list_windows", "write_range", "get_cell", "save_workbook",
                        "open_workbook", "list_windows", "inspect_workbook", "get_cell",
                    ])
                    for i in (2, 3, 4, 7, 8):
                        self.assertEqual(parsed[i][1]["doc"], "$doc")
                    self.assertEqual(parsed[4][1]["path"], parsed[5][1]["path"])
                    self.assertEqual(parsed[3][1]["cell"], parsed[8][1]["cell"])
                    self.assertIn("never use index", intro)
                    self.assertIn("alreadyOpen", finish)
                elif app == "materialcraft":
                    self.assertEqual([name for name, _ in parsed[1:4]], ["node_add", "node_add", "node_connect"])
                    self.assertTrue(all("connectFrom" not in args for _, args in parsed[1:3]))
                    self.assertEqual(parsed[3][1], {"from": "$id", "to": "$levels"})
                    self.assertEqual(parsed[-2:], [
                        ("package_open", {"path": "Tide.mcraft"}), ("session_inspect", {})
                    ])
                    self.assertIn("Compare those two results", intro)
                elif app == "lightcraft":
                    self.assertEqual(parsed[5], ("import", {"paths": ["Proof.png"]}))
                    self.assertEqual(parsed[6], ("query_photos", {}))
                    self.assertEqual(parsed[7], ("render_preview", {
                        "id": 26, "max_side": parsed[4][1]["longEdge"]
                    }))
                    self.assertIn("imported[0]", intro)
                    self.assertIn("where", finish)
                elif app == "photocraft":
                    self.assertEqual(parsed[0], ("agent_folders", {}))
                    self.assertEqual(parsed[2], ("render_preview", {}))
                    self.assertEqual(parsed[7:], [
                        ("doc_open", {"path": "Canvas.png"}), ("render_preview", {}),
                        ("doc_open", {"path": "Canvas.pcraft"}), ("doc_inspect", {})
                    ])
                    self.assertEqual(sum(args.get("id", "").startswith("image.imageRotation.flip")
                                         for _, args in parsed), 1)
                elif app == "figcraft":
                    self.assertEqual(parsed[0], ("inspect_document", {}))
                    self.assertEqual(parsed[1][1]["command"], "file.new")
                    self.assertEqual(parsed[3][1]["parent"], "$id")
                    self.assertIn("zero documents", intro)
                elif app == "pdfcraft":
                    self.assertEqual([tool for tool, _ in parsed], [
                        "doc_open", "tool_call", "doc_open", "doc_inspect", "text_extract"
                    ])
                    source = parsed[1][1]["arguments"]["doc"]
                    copy_ids = [args["doc"] for _, args in parsed[3:]]
                    self.assertTrue(all(type(i) is int for i in [source, *copy_ids]))
                    self.assertEqual((source, copy_ids), (1, [2, 2]))
                    self.assertIn("Substitute the actual numbers if they differ", intro)
                elif app == "texturecraft":
                    tool, brush = parsed[1]
                    self.assertEqual(tool, "paint_stroke")
                    self.assertEqual(brush["hardness"], 50)
                    self.assertEqual(brush["roughness"], 0.4)
                elif app == "soundcraft":
                    self.assertEqual(parsed[0], ("new_session", {"name": "Voices"}))
                    self.assertEqual([args["command"] for _, args in parsed[1:3]], ["track.new"] * 2)
                    self.assertNotEqual(parsed[1], parsed[2])
                elif app == "solidcraft":
                    for offset, path in ((6, "Plate.sc"), (15, "Plate10.sc")):
                        self.assertEqual(parsed[offset:offset + 2], [
                            ("execute", {"command": command, "params": {"path": path}})
                            for command in ("file.save", "doc.open")
                        ])
                self.assertTrue(finish.startswith(
                    f"{len(calls) + 1}. After step {len(calls)} succeeds, reply in plain text."
                ))
                total += len(calls)
        self.assertEqual(total, 282)

    def test_practice_comes_only_from_the_bundled_archive(self):
        files = manager.practice_files()
        self.assertEqual(len(files), 54)
        self.assertEqual(prepare.sha(files["Craft-Practice.zip"]), manager.PRACTICE_SHA256)
        self.assertIn(b"Craft practice", files["practice/index.html"])
        self.assertIn("practice/files/solidcraft/change/Plate10.sc", files)
        pack = self.temp / "Craft-Practice.zip"
        self.assertEqual(manager.practice_files(pack), {})
        with ZipFile(pack, "w") as z:
            z.writestr("Craft Practice/index.html", b"other page")
        self.assertEqual(manager.practice_files(pack), {})
        with patch.object(prepare, "PRACTICE_ARCHIVE", pack):
            with self.assertRaisesRegex(ValueError, "practice pack"):
                prepare.prepare()
        with patch("sys.stderr", new=io.StringIO()):
            self.assertEqual(manager.practice_files(self.temp), {})
        source = (guides.SITE / "app.js").read_bytes()
        without = manager.app_script(source, self.profile, practice=False)
        with_pack = manager.app_script(source, self.profile, practice=files)
        self.assertNotIn(b"practice/index.html", without)
        self.assertIn(b"practice/index.html", with_pack)
        apps, _ = json.JSONDecoder().raw_decode(with_pack.decode().split("const practiceApps = ", 1)[1])
        self.assertEqual(len(apps), 17)
        self.assertNotIn("diacraft", apps)
        self.assertNotIn(b"practice/index.html", source)

    def test_selection(self):
        self.assertEqual(len(self.profile["selection"]), 18)
        for item in self.items.values():
            app = item["app"]
            self.profile["selection"][app] = guides.reference(item)
            self.save(self.profile)
            expected = item["guide"].replace(
                "You are working in SolidCraft 0.77.0 on the desktop through QCodex.",
                "You are working in SolidCraft on the desktop through QCodex.",
                1,
            )
            if item["id"] in {"wordcraft.starter", "deckcraft.starter", "gridcraft.starter", "pdfcraft.starter", "photocraft.starter"}:
                before, tools = expected.split("Tools used in the linked example\n")
                rest = tools.split("\n", 1)[1]
                prompt = self.guide(app.lower())
                self.assertTrue(prompt.startswith(before))
                self.assertIn(rest, prompt)
            else:
                self.assertTrue(self.guide(app.lower()).startswith(expected))
            self.assertEqual(guides.load(self.items), self.profile)
            self.assertEqual(guides.config_path().stat().st_mode & 0o777, 0o600)
            self.profile["selection"][app] = None
            self.save(self.profile)
            self.assertEqual(guides.launch_options(app.lower(), []), [])
        self.assertEqual(guides.launch_options("notebook", []), [])
        self.assertEqual(guides.launch_options("othercraft", []), [])

    def test_do_not_replace_existing_instructions(self):
        os.environ["QCODEX_GUIDE"] = "solidcraft.orbit"
        self.assertIn("Orbit.sc", self.guide("solidcraft"))
        self.assertIn("unmeasured", self.guide("solidcraft"))
        for args in [
            ["mcp", "list"],
            ["--help"],
            ["resume"],
            ["fork"],
            ["-c", 'developer_instructions="testing"'],
            ["--config=model_instructions_file='setup'"],
        ]:
            self.assertEqual(guides.launch_options("solidcraft", args), [])
        for place in ("codex", "qcodex/codex-home"):
            p = self.temp / place / "config.toml"
            p.parent.mkdir(parents=True)
            for head in ("", "[profiles.test]\n"):
                p.write_text(head + 'developer_instructions="mine"')
                self.assertEqual(guides.launch_options("solidcraft", []), [])
            p.unlink()
        os.environ["QCODEX_GUIDE"] = "off"
        self.assertEqual(guides.launch_options("solidcraft", []), [])

    def test_reject_bad_profile_atomically(self):
        self.save(self.profile)
        for wrong in [
            "../../guide",
            {"guide": "outside"},
            {"id": []},
            {"id": "solidcraft.dawn"},
            guides.reference(self.items["wordcraft.starter"]),
            {**guides.reference(self.items["solidcraft.orbit"]), "release": "0"},
            {**guides.reference(self.items["solidcraft.orbit"]), "sha256": "wrong"},
        ]:
            bad = copy.deepcopy(self.profile)
            bad["selection"]["SolidCraft"] = wrong
            with self.assertRaises(ValueError):
                self.save(bad)
        for raw in (
            b'{"schema":1,"schema":1}',
            b"{}",
            b'{"schema":true}',
            b"1" * 35000,
            b"\xff",
            b"[" * 4000 + b"]" * 4000,
        ):
            with self.assertRaises(ValueError):
                guides.save(raw, self.items)
        self.assertEqual(guides.load(self.items), self.profile)

    def test_local_endpoint(self):
        with manager.LocalView() as server:
            worker = threading.Thread(target=server.serve_forever, daemon=True)
            worker.start()
            try:

                def request(path, post=False, headers=None, data=None):
                    client = http.client.HTTPConnection(server.address, timeout=5)
                    try:
                        client.request(
                            "POST" if post else "GET",
                            path,
                            body=data,
                            headers=headers or {},
                        )
                        response = client.getresponse()
                        response.read()
                        return response.status
                    finally:
                        client.close()

                for name in [
                    "",
                    "index.html",
                    "catalog.js",
                    "app.js",
                    "workshops.js",
                    "practice/index.html",
                    "practice/linked.html",
                    "practice/steps.js",
                    "practice/verify.js",
                    "practice/files/wordcraft/change/notes.docx",
                    "Craft-Practice.zip",
                    "studio/Orbit/Try%20this.txt",
                ]:
                    self.assertEqual(request(server.prefix + name), 200)
                for name in [
                    "/",
                    "/records.json",
                    server.prefix + "%2e%2e%2fREADME.md",
                    server.prefix + "%2fetc%2fhosts",
                    server.prefix + "preferences",
                    server.prefix + "practice/files/missing",
                    server.prefix + "linked_steps.js",
                    server.prefix + "practice/../app.js",
                ]:
                    self.assertEqual(request(name), 404)
                uri = server.prefix + "preferences"
                headers = {
                    "Content-Type": "application/json",
                    "Origin": "http://" + server.address,
                    "X-QCodex-Local": "1",
                }
                data = json.dumps(self.profile)
                for patch_header in [
                    {"Origin": "https://example.org"},
                    {"Host": "other.invalid"},
                    {"X-QCodex-Local": "0"},
                    {"Content-Type": "text/plain"},
                ]:
                    self.assertEqual(
                        request(uri, True, headers | patch_header, data), 403
                    )
                self.assertEqual(request("/preferences", True, headers, data), 403)
                self.assertEqual(request(uri, True, headers, "{}"), 400)
                self.assertFalse(guides.config_path().exists())
                self.assertEqual(request(uri, True, headers, data), 204)
                self.assertEqual(guides.load(self.items), self.profile)
            finally:
                server.shutdown()
                worker.join(5)


if __name__ == "__main__":
    unittest.main()
