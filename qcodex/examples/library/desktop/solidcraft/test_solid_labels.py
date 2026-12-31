"""Exercise the optional label view with ordinary and oversized sketch replies."""

import json
import unittest
from unittest.mock import patch

import solid_compact as adapter


class LabelRead(unittest.TestCase):
    def setUp(self):
        self.calls = []
        self.labels = [
            {"kind": "text", "id": f"j{i + 1}", "source": {"text": s, "at": [i, 0]}}
            for i, s in enumerate(["First", "REV B", "Last"])
        ]
        self.row = {
            "id": 3,
            "name": "Text",
            "links": [{"kind": "projected", "id": "p1"}, *self.labels],
            "curves": ["z" * 750000],
        }
        self.args = {
            "command": "sketch.inspect",
            "params": {"sketch": "Text"},
            "document": "d1",
        }
        self.error = None

    def call(self, name, **args):
        self.calls.append((name, args))
        return self.error or adapter.message(self.row)

    def view(self, **args):
        return adapter.dispatch(self.call, "execute", args)

    def page(self, offset=0):
        return json.loads(
            self.view(**self.args, label_offset=offset)["content"][0]["text"]
        )

    def test_only_the_text_links_are_returned(self):
        page = self.page()
        self.assertEqual(self.calls, [("execute", self.args)])
        self.assertEqual(page["total_labels"], 3)
        self.assertEqual(page["labels"][1], {"id": "j2", "text": "REV B", "at": [1, 0]})
        self.assertIsNone(page["next_offset"])
        self.assertNotIn("curves", page)
        self.assertEqual(len(self.page(2)["labels"]), 1)

    def test_edit_order_uses_the_existing_sketch(self):
        page = self.page()
        text = page["edit_order"]
        self.assertLess(text.index("sketch.edit "), text.index("sketch.edit_text"))
        self.assertLess(text.index("sketch.edit_text"), text.index("sketch.finish"))
        self.assertIn("link", text)

    def test_enormous_glyphs_are_paged_with_an_explicit_full_read_available(self):
        snapshot = self.view(**self.args)
        page = json.loads(snapshot["content"][0]["text"])
        self.assertTrue(page["geometry_omitted"])
        self.assertIn("raw_sketch", page["details"])
        self.assertLess(len(snapshot["content"][0]["text"]), 10000)
        self.assertEqual(page["total_labels"], 3)
        self.assertEqual(
            self.view(**self.args, raw_sketch=True), adapter.message(self.row)
        )
        self.assertEqual(self.calls, [("execute", self.args)] * 2)

    @patch.dict("os.environ", SOLIDCRAFT_MCP_COMPACT="off")
    def test_explicit_full_mode_preserves_native_output(self):
        self.assertEqual(self.view(**self.args), adapter.message(self.row))
        self.assertEqual(self.page()["total_labels"], 3)

    def test_short_or_nontext_sketch_preserves_the_original_reply(self):
        self.row["links"] = []
        self.assertEqual(self.view(**self.args), adapter.message(self.row))
        self.row.update(links=self.labels, curves=[])
        self.assertEqual(self.view(**self.args), adapter.message(self.row))

    def test_explicit_raw_read_cannot_affect_an_edit_or_request_two_views(self):
        for opts in ({"raw_sketch": 1}, {"raw_sketch": True, "curve_offset": 0}):
            with self.assertRaises(ValueError):
                self.view(**self.args, **opts)
        with self.assertRaises(ValueError):
            self.view(command="file.save", params={}, raw_sketch=True)
        self.assertFalse(self.calls)

    def test_invalid_call_never_edits_or_reads(self):
        for item in (True, 1.5, -1, "0", None):
            with self.assertRaises(ValueError):
                self.page(item)
        for command in ("solid.box", "sketch.edit_text", "file.save", "sketch.finish"):
            with self.assertRaises(ValueError):
                self.view(command=command, params={}, label_offset=0)
        self.assertEqual(self.calls, [])

    def test_the_native_error_is_preserved(self):
        self.error = adapter.message("No such sketch", True)
        self.assertEqual(self.view(**self.args, label_offset=0), self.error)

    def test_view_is_available_on_execute_only(self):
        names = ["execute", "list_commands", "save", "batch"]
        tools = adapter.compact(
            [
                {"name": n, "inputSchema": {"type": "object", "properties": {}}}
                for n in names
            ]
        )
        exposed = [
            t["name"] for t in tools if "label_offset" in t["inputSchema"]["properties"]
        ]
        self.assertEqual(exposed, ["execute"])

    def test_empty_sketch_and_out_of_range_offset(self):
        self.row["links"] = []
        self.assertEqual(self.page()["labels"], [])
        with self.assertRaises(ValueError):
            self.page(1)

    def test_unicode_and_long_text_never_hide_a_later_label(self):
        self.row["links"] = [
            {"kind": "text", "id": f"j{i + 1}", "source": {"text": s, "at": [i, 0]}}
            for i, s in enumerate(["🐚" * 12000] + ["図面" * 44] * 74 + ["REV A"])
        ]
        found = []
        index = 0
        for _ in range(100):
            page = self.page(index)
            self.assertLess(len(json.dumps(page)), 10000)
            found.extend(page["labels"])
            following = page["next_offset"]
            if following is None:
                break
            self.assertGreater(following, index)
            index = following
        self.assertEqual([t["id"] for t in found], [v["id"] for v in self.row["links"]])
        self.assertNotIn("text", found[0])
        self.assertTrue(found[0]["truncated"])
        self.assertEqual(found[-1]["text"], "REV A")

    def test_unrecognized_text_metadata_is_not_reported_as_an_empty_sketch(self):
        for key in ("source", "id"):
            self.row["links"] = [{k: v for k, v in self.labels[0].items() if k != key}]
            with self.assertRaises(ValueError):
                self.page()


if __name__ == "__main__":
    unittest.main()
