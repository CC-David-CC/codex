"""Read selected geometry from an imported drawing without treating guide lines as edges."""

import json
import unittest

import solid_compact as adapter


class CurvePages(unittest.TestCase):
    def setUp(self):
        self.calls = []
        self.sketch = {
            "id": 7,
            "name": "Drawing",
            "points": ["omitted"] * 7000,
            "curves": [
                {
                    "id": f"l{n}",
                    "type": "line",
                    "construction": n in {2, 4},
                    "start_at": [n, 0],
                    "end_at": [n, 10],
                }
                for n in range(87)
            ]
            + [
                {
                    "id": "a8",
                    "type": "arc",
                    "construction": False,
                    "center_at": [1, 5],
                    "radius": 3,
                }
            ],
            "profiles": [
                {"area_mm2": 25, "curves": ["a8"], "hole_pieces": []},
                {
                    "area_mm2": 100,
                    "curves": ["l0", "l5", "l11", "l3"],
                    "hole_pieces": [["a8"], ["a7"]],
                },
            ],
        }
        self.params = {"sketch": "Drawing"}

    def view(self, **args):
        def call(name, **values):
            self.calls.append((name, values))
            return adapter.message(self.sketch)

        return adapter.dispatch(
            call,
            "execute",
            {
                "command": "sketch.inspect",
                "params": self.params,
                "document": "d7",
                **args,
            },
        )

    def page(self, offset=0):
        raw = self.view(curve_offset=offset)["content"][0]["text"]
        self.assertLess(len(raw), 8500)
        return json.loads(raw)

    def test_original_ids_outlines_holes_and_construction(self):
        start = 0
        all_rows = []
        while start is not None:
            page = self.page(start)
            self.assertEqual(page["offset"], start)
            self.assertEqual(page["total_curves"], 88)
            self.assertEqual(page["construction_count"], 2)
            self.assertEqual(page["profile_count"], 2)
            self.assertEqual(page["largest_profile"]["area_mm2"], 100)
            self.assertEqual(page["largest_profile"]["opening_count"], 2)
            self.assertNotIn("points", page)
            self.assertGreater(len(page["curves"]), 0)
            all_rows += page["curves"]
            start = page["next_offset"]
        self.assertEqual(
            [row["id"] for row in all_rows], [c["id"] for c in self.sketch["curves"]]
        )
        self.assertEqual(
            [r["id"] for r in all_rows if r["on_largest_outline"]],
            ["l0", "l3", "l5", "l11"],
        )
        self.assertEqual([r["id"] for r in all_rows if r["construction"]], ["l2", "l4"])
        self.assertEqual(all_rows[-1]["center_at"], [1, 5])
        self.assertEqual(all_rows[-1]["radius"], 3)
        for name, call in self.calls:
            self.assertEqual(name, "execute")
            self.assertEqual(
                call,
                {
                    "command": "sketch.inspect",
                    "params": {"sketch": "Drawing"},
                    "document": "d7",
                },
            )

    def test_no_guesses_about_empty_and_open_profiles(self):
        self.sketch["profiles"] = []
        reply = self.page()
        self.assertIsNone(reply["largest_profile"])
        self.assertNotIn("on_largest_outline", reply["curves"][0])
        self.sketch["curves"] = []
        self.assertEqual(self.page()["curves"], [])
        self.assertIsNone(self.page()["next_offset"])
        with self.assertRaises(ValueError):
            self.page(1)

    def test_reject_ambiguous_views_before_contacting_the_editor(self):
        for value in (True, False, -2, 1.5, "0", None):
            with self.assertRaises(ValueError):
                self.page(value)
        with self.assertRaises(ValueError):
            self.view(label_offset=0, curve_offset=0)
        for key in ("curve_offset", "label_offset"):
            with self.assertRaises(ValueError):
                self.view(curve_offset=0, params={"sketch": "Drawing", key: 0})
        self.assertEqual(self.calls, [])

    def test_nested_view_uses_the_same_reader_and_never_reaches_the_engine(self):
        self.sketch["links"] = [{"kind": "text", "id": "j5", "source": {"text": "One"}}]
        for key in ("label_offset", "curve_offset"):
            params = {"sketch": "Drawing", key: 0}
            ready = self.view(params=params)
            self.assertEqual(ready, self.view(**{key: 0}))
            self.assertIn(key, params)
            self.assertNotIn(key, self.calls[-2][1]["params"])

    def test_hints_require_verification_and_separate_label_reads(self):
        self.sketch["links"] = [{"kind": "text", "id": "j5", "source": {"text": "One"}}]
        page = self.page()
        self.assertTrue(page["page_lines_off_outline"])
        self.assertIn("sketch.edit", page["guide_hint"])
        self.assertIn("sketch.finish", page["guide_hint"])
        self.assertEqual(page["text_labels"], 1)
        self.assertIn("label_offset", page["label_hint"])
        self.assertNotIn("One", page["label_hint"])

    def test_geometry_metadata_must_be_explicit(self):
        del self.sketch["curves"][0]["construction"]
        with self.assertRaises(ValueError):
            self.page()
        self.sketch["curves"] = [
            {"id": "p2", "type": "spline", "construction": False, "knots": [0.3] * 4000}
        ]
        result = self.page()["curves"][0]
        self.assertNotIn("knots", result)
        self.assertEqual(result["type"], "spline")


if __name__ == "__main__":
    unittest.main()
