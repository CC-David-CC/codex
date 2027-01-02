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

    def test_measured_extents_are_independent_of_parameters_and_origin(self):
        bounds = {"min": [-18.35, -37.1, 17.4], "max": [18.35, 72.9, 23.4]}
        body = {"name": "Lid", "bbox": bounds, "volume_mm3": 23497.937}
        for tool in ("inspect_design", "measure"):
            source = {"bodies": [body], "document_id": "exact-ID"}
            if tool == "inspect_design":
                source.update(units="mm", params=[{"name": "length", "value": 106}])
            else:
                source.update(body_count=1)
            text = json.dumps(source).replace("23497.937", "23497.937000000000001")
            self.reply = {
                "content": [{"type": "text", "text": text, "extra": 1}],
                "structuredContent": {"result": source, "other": 2},
                "extra": 3,
            }
            result = adapter.dispatch(self.call, tool, {"document": "exact-ID"})
            field = "bbox_size_mm_xyz"
            expected = {**source, field: [36.7, 110, 6]}
            part = result["content"][0]
            self.assertEqual(json.loads(part["text"]), expected)
            self.assertIn("23497.937000000000001", part["text"])
            self.assertEqual(part["extra"], 1)
            self.assertEqual(result["extra"], 3)
            self.assertEqual(result["structuredContent"], {"result": expected, "other": 2})
            self.assertNotIn(field, source)
            self.assertEqual(self.reply["content"][0]["text"], text)
        self.assertEqual([r[0] for r in self.reads], ["inspect_design", "measure"])

    def test_size_hint_skips_ambiguous_or_invalid_bounds_and_raw_output(self):
        bounds = {"min": [0, 0, 0], "max": [4, 5, 0]}
        body = {"name": "Sheet", "bbox": bounds, "volume_mm3": 0}
        design = {"units": "mm", "bodies": [body]}
        for data in (
            dict(design, units="in"),
            dict(design, bbox_size_mm_xyz=[1, 2, 3]),
            dict(design, bodies=[]),
            dict(design, bodies=[body, body]),
            dict(design, bodies=["only names"]),
            dict(design, bodies=[{"bbox": bounds}]),
            dict(design, body_count=2),
            *(dict(design, bodies=[dict(body, bbox=dict(bounds, max=value))])
              for value in ([False, 2, 0], [1, -1, 0], [2], ["2", 3, 4],
                            [None, 2, 0], [float("inf"), 2, 0], [float("nan"), 0, 0])),
        ):
            self.reply = adapter.message(data)
            self.assertIs(self.view(), self.reply)
        self.reply = adapter.message(design)
        with patch.dict("os.environ", SOLIDCRAFT_MCP_COMPACT="off"):
            self.assertIs(self.view(), self.reply)
        self.assertEqual(json.loads(self.view()["content"][0]["text"])["bbox_size_mm_xyz"], [4, 5, 0])
        self.assertIs(adapter.dispatch(self.call, "measure", {"items": ["Sheet"]}), self.reply)
        self.reply["structuredContent"] = {"result": {}}
        self.assertIs(self.view(), self.reply)
        self.reply = adapter.message(design, True)
        self.assertIs(self.view(), self.reply)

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
