"""Independent tests of the optional check for extruded rectangular plates."""

import json
import math
import unittest
from copy import deepcopy

import solid_plates

import solid_compact


class PlateMeasurements(unittest.TestCase):
    def setUp(self):
        self.reads = []
        self.changed = False
        self.design = {
            "units": "mm",
            "revision": 4,
            "bodies": [{"name": "Tile"}],
            "timeline": [
                {
                    "id": 3,
                    "type": "ExtrudeFeature",
                    "suppressed": False,
                    "rolled_back": False,
                }
            ],
            "sketches": [{"id": 1, "profiles": 2, "curves": 5}],
        }
        corners = [[0, 0], [40, 0], [40, 20], [0, 20]]
        net = 800 - math.pi * 4
        self.sketch = {
            "id": 1,
            "name": "Outline",
            "world_plane": {
                "origin": [0, 0, 0],
                "x_dir": [1, 0, 0],
                "y_dir": [0, 1, 0],
            },
            "curves": [
                {"id": str(i), "type": "line", "construction": False} for i in range(4)
            ]
            + [
                {
                    "id": "rim",
                    "type": "circle",
                    "center_at": [30, 10],
                    "radius": 2,
                    "construction": False,
                }
            ],
            "profiles": [
                {
                    "holes": [["rim"]],
                    "area_mm2": net,
                    "outer_pieces": [
                        {"curve": str(i), "start": p, "end": corners[(i + 1) % 4]}
                        for i, p in enumerate(corners)
                    ],
                },
                {"holes": [], "area_mm2": 4 * math.pi},
            ],
        }
        self.wall = {
            "surface_type": "cylinder",
            "cylinder": {"origin": [30, 10, 0], "axis": [0, 0, -1], "radius": 2},
            "centroid": [30, 10, 2.5],
            "area": 20 * math.pi,
            "exact": True,
        }
        self.faces = [
            {
                "surface_type": "plane",
                "exact": True,
                "plane_normal": [0, 0, n],
                "centroid": [20, 10, z],
                "area": net,
            }
            for n, z in [(1, 5), (-1, 0)]
        ]
        self.faces += [
            {"surface_type": "plane", "exact": True, "plane_normal": norm}
            for norm in [[1, 0, 0], [-1, 0, 0], [0, 1, 0], [0, -1, 0]]
        ]
        self.faces.append(self.wall)
        self.body = {
            "name": "Tile",
            "volume_mm3": net * 5,
            "closed": True,
            "faces": 7,
            "bbox": {"min": [0, 0, 0], "max": [40, 20, 5]},
        }
        self.measured = {
            "body_count": 1,
            "bodies": [self.body],
            "total": {"volume_mm3": net * 5},
        }
        self.shape = {"body": "Tile", "faces": self.faces}

    def read(self, tool, **args):
        self.assertEqual(args["document"], "own")
        cmd = args.get("command", tool)
        self.reads.append(cmd)
        if cmd == "document.inspect" and self.changed and self.reads.count(cmd) > 1:
            return solid_compact.message(dict(self.design, revision=5))
        result = {
            "doc.info": {"document_id": "own"},
            "document.inspect": self.design,
            "timeline.inspect": {"definition": {"sketch": 1, "operation": "new_body"}},
            "sketch.inspect": self.sketch,
            "measure": self.measured,
            "body_topology": self.shape,
        }[cmd]
        return solid_compact.message(result)

    def check(self):
        prompt = {"summary": True, "document": "own"}
        raw = solid_compact.message(self.measured)
        raw["structuredContent"] = {"result": self.measured}
        before = deepcopy(raw)
        reply = solid_plates.describe(self.read, prompt, raw)
        self.assertEqual(before, raw)
        data = json.loads(reply["content"][0]["text"])
        self.assertEqual(data, reply["structuredContent"]["result"])
        note = data.pop("plate_check", None)
        self.assertEqual(data, self.measured)
        return note

    def test_known_hole_in_a_saved_plate(self):
        note = self.check()
        self.assertEqual(note["status"], "verified")
        self.assertEqual(note["matching_through_walls"], 1)
        self.assertEqual(note["measured_thickness_mm"], 5)
        self.assertEqual(note["sketch_rectangle_mm"], [40, 20])
        self.assertEqual(note["sketch_hole_diameters_mm"], [4])
        self.assertIn("matches", note["finding"])
        self.assertAlmostEqual(note["expected_volume_mm3"], 4000 - 20 * math.pi)
        self.assertEqual(self.reads.count("document.inspect"), 2)

    def test_same_box_with_an_extruded_hole_interior(self):
        self.faces.pop()
        for cap in self.faces[:2]:
            cap["area"] = 800
        self.body.update(faces=6, volume_mm3=4000)
        self.measured["total"]["volume_mm3"] = 4000
        note = self.check()
        self.assertEqual(note["status"], "mismatch")
        self.assertEqual(note["matching_through_walls"], 0)
        self.assertIn("fills", note["warning"])

    def test_nominal_volume_and_face_count_are_not_enough(self):
        for field, value in (("origin", [10, 10, 0]), ("radius", 1)):
            with self.subTest(field=field):
                old = self.wall["cylinder"][field]
                self.wall["cylinder"][field] = value
                self.assertEqual(self.check()["status"], "mismatch")
                self.wall["cylinder"][field] = old
        self.wall["area"] *= 0.5
        self.assertEqual(self.check()["status"], "mismatch")

    def test_unreliable_topology_or_stale_revision_cannot_pass(self):
        self.wall["exact"] = False
        self.assertEqual(self.check()["status"], "unverified")
        self.wall["exact"] = True
        self.reads.clear()
        self.changed = True
        self.assertEqual(self.check()["status"], "unverified")

    def test_off_axis_sketch_and_bad_numbers_do_not_certify_the_part(self):
        self.sketch["world_plane"]["x_dir"] = [0, 1, 0]
        self.assertEqual(self.check()["status"], "unverified")
        self.sketch["world_plane"]["x_dir"] = [1, 0, 0]
        self.sketch["curves"][-1]["radius"] = float("inf")
        self.assertEqual(self.check()["status"], "unverified")

    def test_measurements_of_unrelated_designs_are_unchanged(self):
        self.design["timeline"][0]["type"] = "RevolveFeature"
        self.assertIsNone(self.check())
        self.assertNotIn("body_topology", self.reads)
        self.reads.clear()
        self.body["closed"] = False
        self.assertIsNone(self.check())
        self.assertFalse(self.reads)

    def test_error_and_item_measurements_are_returned_verbatim(self):
        for raw, args in [
            (solid_compact.message("unknown", True), {}),
            (solid_compact.message(self.measured), {"items": ["edge"]}),
        ]:
            self.assertIs(solid_plates.describe(self.read, args, raw), raw)
        self.assertFalse(self.reads)


if __name__ == "__main__":
    unittest.main()
