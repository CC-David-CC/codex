"""Import flat DXF designs through the running editor and its native permissions."""

import json
import unittest

import solid_compact as adapter


class Dxf(unittest.TestCase):
    def setUp(self):
        self.calls = []
        self.tab = {"document_id": "chosen"}
        self.shape = {"edges": 17, "width": 180, "height": 80}
        self.imported = {
            "curves": 9,
            "sketch": 28,
            "text_sketch": 31,
            "texts": 2,
            "warnings": ["skipped a hatch"],
        }

    def call(self, tool, /, **options):
        self.calls.append((tool, options))
        if tool == "new_design":
            return adapter.message(self.tab)
        if options["command"] == "sketch.drawing_bounds":
            if not self.shape:
                return adapter.message("Unreadable DXF", True)
            return adapter.message(self.shape)
        if options["command"] == "sketch.insert_dxf":
            if not self.imported:
                return adapter.message("DXF read failed", True)
            return adapter.message(self.imported)
        raise AssertionError((tool, options))

    def run_import(self, **args):
        try:
            return adapter.dispatch(self.call, "import_dxf", args)
        except (ValueError, TypeError) as exc:
            return adapter.message(str(exc), True)

    def test_dxf_discovery(self):
        tools = adapter.compact([])
        (action,) = [r for r in tools if r["name"] == "import_dxf"]
        self.assertEqual(action["inputSchema"]["required"], ["path"])
        self.assertFalse(action["inputSchema"]["additionalProperties"])

    def test_preflight_new_design_then_one_pinned_edit(self):
        reply = self.run_import(path="Shelf.DXF", title="Checks")
        self.assertFalse(reply.get("isError"), reply)
        data = json.loads(reply["content"][0]["text"])
        self.assertEqual(data["document_id"], "chosen")
        self.assertEqual(data["text_sketch"], 31)
        self.assertEqual(data["warnings"], self.imported["warnings"])
        self.assertEqual(len(self.calls), 3)
        self.assertEqual(
            self.calls[0],
            (
                "execute",
                {
                    "command": "sketch.drawing_bounds",
                    "params": {"path": "Shelf.DXF", "format": "dxf"},
                },
            ),
        )
        self.assertEqual(
            self.calls[1], ("new_design", {"new_tab": True, "name": "Checks"})
        )
        self.assertEqual(
            self.calls[2],
            (
                "execute",
                {
                    "command": "sketch.insert_dxf",
                    "params": {
                        "path": "Shelf.DXF",
                        "plane": "XY",
                        "name": "Drawing",
                        "text_sketch": True,
                    },
                    "document": "chosen",
                },
            ),
        )

    def test_failed_preflight_creates_no_draft(self):
        self.shape = None
        error = self.run_import(path="Missing.dxf")
        self.assertTrue(error["isError"])
        self.assertIn("Unreadable DXF", str(error))
        self.assertEqual(len(self.calls), 1)

    def test_invalid_options_do_not_touch_editor(self):
        for args in (
            {},
            {"path": ""},
            {"path": 42},
            {"path": "Plan.pdf"},
            {"path": "Plan.dxf", "title": "a/b"},
            {"path": "Plan.dxf", "sketch_name": "Text"},
            {"path": "Plan.dxf", "overwrite": True},
        ):
            self.assertTrue(self.run_import(**args).get("isError"))
        self.assertFalse(self.calls)

    def test_missing_tab_id_never_edits_active_design(self):
        self.tab = {}
        self.assertTrue(self.run_import(path="Plan.dxf")["isError"])
        self.assertEqual(len(self.calls), 2)

    def test_unseparated_or_incomplete_import_is_explicit(self):
        for bad in (
            None,
            {"curves": 3, "texts": 1, "sketch": 8},
            {"curves": 2, "texts": 3, "sketch": 4, "text_sketch": 4},
        ):
            self.imported = bad
            reply = self.run_import(path="Plan.dxf")
            self.assertTrue(reply["isError"])
            self.assertIn("chosen", str(reply))

    def test_lines_only_are_valid(self):
        self.imported = {"curves": 5, "sketch": 7, "texts": 0}
        reply = self.run_import(path="Plan.dxf", sketch_name="Plates")
        self.assertFalse(reply.get("isError"))
        self.assertEqual(self.calls[-1][1]["params"]["name"], "Plates")


if __name__ == "__main__":
    unittest.main()
