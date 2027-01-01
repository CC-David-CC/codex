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

    def test_selection(self):
        self.assertEqual(len(self.profile["selection"]), 18)
        for item in self.items.values():
            app = item["app"]
            self.profile["selection"][app] = guides.reference(item)
            self.save(self.profile)
            self.assertTrue(self.guide(app.lower()).startswith(item["guide"]))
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
                    "studio/Orbit/Try%20this.txt",
                ]:
                    self.assertEqual(request(server.prefix + name), 200)
                for name in [
                    "/",
                    "/records.json",
                    server.prefix + "%2e%2e%2fREADME.md",
                    server.prefix + "%2fetc%2fhosts",
                    server.prefix + "preferences",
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
