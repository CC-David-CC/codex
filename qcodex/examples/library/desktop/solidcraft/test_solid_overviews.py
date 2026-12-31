"""Check that large sketch reads keep the design context and the exact target."""

import json
import sys
import unittest
from unittest.mock import patch

import solid_compact as adapter


class Inspect(unittest.TestCase):
    def setUp(self):
        self.reads = []
        self.row = {
            "id": 3,
            "name": "Drawing",
            "constraints": [1, 2],
            "points": [3, 4],
            "curves": [{"id": "c1"}, {"id": "c2"}],
            "profiles": [{"area_mm2": 33}],
            "links": [{"kind": "text"}, {"kind": "projection"}],
        }

    def call(self, tool, **args):
        self.reads.append((tool, args))
        return self.reply

    def view(self, **args):
        return adapter.dispatch(self.call, "inspect_design", args)

    def test_only_empty_document_on_an_overview_means_the_current_design(self):
        self.reply = adapter.message({})
        self.view(document="")
        self.assertEqual(self.reads, [("inspect_design", {})])
        for doc in (None, 44, " ", "absent", "Open File"):
            self.view(document=doc)
            self.assertEqual(self.reads[-1], ("inspect_design", {"document": doc}))
        adapter.dispatch(self.call, "save", {"document": ""})
        self.assertEqual(self.reads[-1], ("save", {"document": ""}))

    def test_long_reply_retains_non_sketch_fields_and_points_to_detail(self):
        design = {
            "name": "Sheet",
            "selection": [1],
            "timeline": [2],
            "bodies": [3],
            "sketches": [
                dict(self.row, points=["x" * 700000]),
                {"id": 5, "error": "missing"},
            ],
        }
        self.reply = adapter.message(design)
        result = self.view(sketches=True, document="exact-ID", timeline="summary")
        self.assertEqual(
            self.reads,
            [
                (
                    "inspect_design",
                    {"document": "exact-ID", "sketches": True, "timeline": "summary"},
                )
            ],
        )
        text = result["content"][0]["text"]
        d = json.loads(text)
        self.assertLess(len(text), 2000)
        self.assertEqual(d["sketches_summarized"], [3])
        self.assertIn("curve_offset", d["sketch_details"])
        self.assertIn("label_offset", d["sketch_details"])
        self.assertEqual(d["sketches"][1], design["sketches"][1])
        self.assertEqual(d["sketches"][0]["text_labels"], 1)
        self.assertEqual(d["sketches"][0]["profiles"], 1)
        self.assertEqual(d["sketches"][0]["curves"], 2)
        self.assertEqual(d["sketches"][0]["points"], 1)
        for k in ("name", "selection", "timeline", "bodies"):
            self.assertEqual(d[k], design[k])

    def test_short_full_and_raw_sketch_reads_are_unchanged(self):
        self.reply = adapter.message({"sketches": [self.row]})
        self.assertIs(self.view(sketches=True), self.reply)
        self.reply = adapter.message(
            {"sketches": [dict(self.row, points=["a" * 60000])]}
        )
        self.assertIs(
            adapter.dispatch(
                self.call,
                "execute",
                {"command": "sketch.inspect", "params": {"sketch": "Drawing"}},
            ),
            self.reply,
        )
        self.assertIs(self.view(sketches=["Drawing"]), self.reply)
        self.reply = adapter.message("Error: " + "b" * 60000, True)
        self.assertIs(self.view(sketches=True), self.reply)

    def test_schema_describes_the_selection(self):
        props = {"document": {}, "sketches": {"anyOf": [{"type": "string"}]}}
        with patch.object(sys, "argv", ["wrapper", "--headless"]):
            adapter.compact(
                [{"name": "inspect_design", "inputSchema": {"properties": props}}]
            )
        self.assertEqual(props["document"]["minLength"], 1)
        self.assertIn("summary", props["sketches"]["description"])
        self.assertIn("summary", props["sketches"]["anyOf"][0]["enum"])


if __name__ == "__main__":
    unittest.main()
