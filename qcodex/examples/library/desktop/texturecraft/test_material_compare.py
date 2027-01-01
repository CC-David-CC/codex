"""Check comparison failures in a temporary workspace with simulated editor replies and genuine projects."""

import base64
from copy import deepcopy
import json
import os
from pathlib import Path
import shutil
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch
import zipfile

import material_compare as compare

WORKSHOP = Path(__file__).with_name("Sea-Glass")
ORIGINAL = "Polished.tcraft"
VARIANT = "Frosted.tcraft"


def response(value):
    return {"result": {"content": [{"type": "text", "text": json.dumps(value)}]}}


class CompareTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.base = Path(temp.name)
        self.source = self.base / "Renamed.mcraft"
        shutil.copyfile(WORKSHOP / "SeaGlass.mcraft", self.source)
        self.args = dict(source=self.source.name, original=ORIGINAL, variant=VARIANT, parameter="wear", value=0.8)
        self.calls = []
        self.wear = 0.22
        self.file = None
        self.exists = False
        self.headless = True
        self.change = lambda name, reply: reply
        self.paths = SimpleNamespace(
            arguments=lambda base, app, tool, fields: fields,
            returned_path=lambda app, tool, reply: None,
        )

    def state(self):
        values = [self.wear] * 3 + [1]
        entry = dict(id="wear", label="Surface wear", value=dict(t="color", v=values))
        link = dict(package="SeaGlass.mcraft", graph="SeaGlass", params=[entry])
        fill = dict(id=7, visible=True, kind="fill", fill=dict(link=link))
        return dict(projectOpen=self.exists, modified=False, path=self.file, mesh={"source": "builtin:sphere"},
                    textureSets=[{"resolution": 256}], selectedLayers=[7], layers=[fill])

    def forward(self, request):
        call = request["params"]
        name, args = call["name"], call["arguments"]
        self.calls.append(name)
        if name == "project_new":
            self.exists = True
            value = self.state()
        elif name == "material_load":
            value = {"layer": 7}
        elif name == "session_inspect":
            value = self.state()
        elif name == "command_run":
            self.assertEqual(args["id"], "material.link.set")
            self.assertEqual(args["params"], {"layer": 7, "id": "wear", "value": [0.8, 0.8, 0.8, 1]})
            self.wear = 0.8
            value = {"layer": 7, "cooked": True}
        elif name == "project_save":
            self.file = args["path"]
            shutil.copyfile(WORKSHOP / "Reference" / self.file, self.base / self.file)
            value = {"path": str(self.base / self.file)}
        elif name == "project_open":
            self.file = args["path"]
            self.wear = {ORIGINAL: 0.22, VARIANT: 0.8}[self.file]
            value = self.state()
        elif name in compare.PREVIEWS.values():
            picture = WORKSHOP / "Reference" / Path(self.file).with_suffix(".png")
            png = base64.b64encode(picture.read_bytes()).decode()
            return self.change(name, {"result": {"content": [dict(type="image", mimeType="image/png", data=png)]}})
        else:
            self.fail(name)
        return self.change(name, response(value))

    def run_case(self, fail=False, **edits):
        params = {"name": compare.NAME, "arguments": dict(self.args, **edits)}
        with patch.dict("sys.modules", session_paths=self.paths), patch.object(compare.time, "sleep"):
            out = compare.compare(self.forward, {"params": params}, self.base, self.headless)
        body = json.loads(out["content"][0]["text"])
        self.assertEqual(out.get("isError", False), fail, body)
        self.assertEqual(len(out["content"]), 1 if fail else 3)
        return body

    def test_only_offer_when_supported(self):
        tools = [{"name": name} for name in sorted(compare.TOOLS)]
        initial = deepcopy(tools)
        self.assertNotIn(compare.NAME, {t["name"] for t in compare.menu(tools, True, True)})
        for headless, preview in ((True, "viewport_render"), (False, "viewport_screenshot")):
            items = tools + [{"name": preview}]
            for examples in (True, False):
                result = compare.menu(items, examples, headless)
                self.assertEqual(result[-1]["name"], compare.NAME)
                self.assertEqual(result, compare.menu(result, examples, headless))
                self.assertEqual("SeaGlass.mcraft" in result[-1]["description"], examples)
                load = next(t for t in result if t["name"] == "material_load")
                self.assertIn(".mcmat", load["description"])
        self.assertEqual(initial, tools)

    def test_one_change_and_two_verified_reopens(self):
        result = self.run_case()
        self.assertEqual(result["original"], {"file": ORIGINAL, "value": 0.22, "reopened": True})
        self.assertEqual(result["variant"], {"file": VARIANT, "value": 0.80, "reopened": True})
        self.assertEqual(self.calls.count("command_run"), 1)
        self.assertEqual(self.calls.count("project_save"), 2)
        self.assertEqual(self.calls.count("project_open"), 2)
        self.assertEqual(self.calls.count("viewport_render"), 2)
        self.assertEqual(self.file, VARIANT)
        self.assertTrue(set(self.calls[self.calls.index("project_open"):]) <=
                        {"project_open", "session_inspect", "viewport_render"})

    def test_window_and_parameter_label(self):
        self.headless = False
        self.assertEqual(self.run_case(parameter="Surface wear")["input"], "wear")
        self.assertEqual(self.calls.count("viewport_screenshot"), 2)

    def test_bad_args_never_open_an_editor(self):
        for field, bad in [
            ("original", VARIANT.lower()), ("variant", "folder/a.tcraft"), ("source", "/example.mcraft"),
            ("variant", "..\\abc.tcraft"), ("source", "unknown.mcraft"), ("value", False),
            ("value", 2), ("value", float("nan")), ("resolution", True), ("resolution", 1023),
            ("another", True), ("parameter", "  "), ("original", "same.mcraft"),
        ]:
            with self.subTest(field=field, bad=bad):
                self.assertEqual(self.run_case(True, **{field: bad})["confirmed_saves"], [])
        self.assertEqual(self.calls, [])

    def test_output_aliases_are_untouched(self):
        for link in (os.symlink, os.link):
            path = self.base / VARIANT
            link(self.source, path)
            self.run_case(True)
            self.assertEqual(self.calls, [])
            path.unlink()
        self.assertEqual(self.source.read_bytes(), (WORKSHOP / "SeaGlass.mcraft").read_bytes())

    def test_existing_work_stays_open(self):
        for updates in ({"modified": True}, {"path": ORIGINAL}, {"history": {"depth": 1}},
                        {"history": {"depth": 0, "redo": "Paint"}}, {"project": "Artwork"}):
            state = dict(self.state(), projectOpen=True, project="Untitled", history={"depth": 0})
            state.update(updates)
            self.calls.clear()
            self.change = lambda name, reply: response(state)
            self.run_case(True)
            self.assertEqual(self.calls, ["session_inspect"])

    def test_incompatible_parameter_before_save(self):
        for edits in (dict(parameter="missing"), dict(value=0.22)):
            self.run_case(True, **edits)
            self.assertNotIn("project_save", self.calls)
            self.exists = False

    def test_different_access_root(self):
        self.paths.arguments = lambda base, app, tool, fields: {"path": "/outside/request"}
        self.run_case(True)
        self.assertEqual(self.calls, [])

    def test_failed_cook_reports_partial_save(self):
        self.change = lambda n, r: response({"layer": 7, "cooked": False}) if n == "command_run" else r
        result = self.run_case(True)
        self.assertEqual(result["confirmed_saves"], [str(self.base / ORIGINAL)])
        self.assertFalse((self.base / VARIANT).exists())

    def test_failed_second_save_reports_only_the_first(self):
        def reject_save(name, reply):
            if name == "project_save" and self.file == VARIANT:
                (self.base / VARIANT).unlink()
                return {"error": {"message": "write failed"}}
            return reply

        self.change = reject_save
        result = self.run_case(True)
        self.assertEqual(result["confirmed_saves"], [str(self.base / ORIGINAL)])
        self.assertEqual(result["reason"], "write failed")
        self.assertNotIn("project_open", self.calls)

    def test_native_failure_stops_the_workflow(self):
        def unavailable(name, reply):
            if name == "material_load":
                return {"result": {"isError": True, "content": [{"type": "text", "text": "Cooker unavailable"}]}}
            return reply

        self.change = unavailable
        self.assertIn("Cooker unavailable", self.run_case(True)["reason"])
        self.assertNotIn("project_save", self.calls)

    def test_wrong_reopened_file_is_detected(self):
        self.change = lambda n, r: response(dict(self.state(), path="Wrong.tcraft")) if n == "project_open" else r
        result = self.run_case(True)
        self.assertEqual(len(result["confirmed_saves"]), 2)
        self.assertEqual(result["readbacks"], [])
        self.assertNotIn("viewport_render", self.calls)

    def test_layer_selection_changed(self):
        def change(name, reply):
            if name == "session_inspect" and self.file:
                return response(dict(self.state(), selectedLayers=[4]))
            return reply

        self.change = change
        self.run_case(True)
        self.assertNotIn("command_run", self.calls)

    def test_damaged_embedding_in_second_file(self):
        def corrupt(name, reply):
            if name == "project_save" and self.file == VARIANT:
                with zipfile.ZipFile(self.base / self.file, "w") as target:
                    target.writestr("resources/SeaGlass.mcraft", b"z" * self.source.stat().st_size)
            return reply

        self.change = corrupt
        result = self.run_case(True)
        self.assertIn("original material", result["reason"])
        self.assertNotIn("project_open", self.calls)

    def test_stale_second_preview_is_reported(self):
        pictures = []

        def stale(name, reply):
            if name == "viewport_render":
                pictures.append(reply)
                return pictures[0]
            return reply

        self.change = stale
        result = self.run_case(True)
        self.assertEqual(len(result["readbacks"]), 2)
        self.assertIn("identical", result["reason"])

    def test_no_preview_no_success(self):
        self.change = lambda n, r: {"result": {"content": []}} if n == "viewport_render" else r
        self.assertIn("PNG preview", self.run_case(True)["reason"])


if __name__ == "__main__":
    unittest.main()
