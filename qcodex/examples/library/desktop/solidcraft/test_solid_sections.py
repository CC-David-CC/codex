"""Offline tests for section subtotals and independent, read-only checks."""

import json
import unittest
from copy import deepcopy
from itertools import product

from solid_sections import describe


def reply(value):
    return {"content": [{"type": "text", "text": json.dumps(value)}], "isError": False}


def text(message):
    return json.loads(message["content"][0]["text"])


def stock():
    axes = ((21, 25), (-12, -7), (1, 7))
    corners = list(product(*axes))
    edges = []
    for a, b in product(corners, repeat=2):
        if a < b and sum(x != y for x, y in zip(a, b)) == 1:
            edges.append(
                {
                    "index": len(edges),
                    "start": list(a),
                    "end": list(b),
                    "length": sum(y - x for x, y in zip(a, b)),
                    "mid": [(x + y) / 2 for x, y in zip(a, b)],
                }
            )
    return {"body": "Part", "edges": edges}


class Sections(unittest.TestCase):
    def setUp(self):
        self.args = {
            "document": "id-2",
            "command": "inspect.section.measure",
            "params": {"plane": "XY", "at": 4},
        }
        self.shape = stock()
        self.body = {
            "name": "Part",
            "closed": True,
            "face_types": {"plane": 6},
            "kernel": {"shells": 1, "edges": 12, "faces": 6, "vertices": 8},
            "vertices": 8,
            "edges": 12,
            "faces": 6,
            "volume_mm3": 120,
            "area_mm2": 148,
        }
        self.design = {"units": "mm", "revision": 58, "bodies": [self.body]}
        self.raw = {
            "normal": [0, 0, 1],
            "origin": [0, 0, 4],
            "area_mm2": 0,
            "bodies": [],
            "unmeasured": [{"body": "Part", "reason": "cannot close section"}],
        }
        self.calls = []

    def backend(self, name, **params):
        self.assertEqual(params["document"], "id-2")
        self.calls.append((name, params))
        if name == "inspect_design":
            return reply(self.design)
        self.assertEqual(name, "execute")
        if params["command"] == "inspect.section.measure":
            self.assertEqual(self.args, params)
            return reply(self.raw)
        self.assertEqual(
            params,
            {"command": "model.edges", "params": {"body": "Part"}, "document": "id-2"},
        )
        return reply(self.shape)

    def check(self, backend=None):
        src = reply(self.raw)
        before = deepcopy(src)
        result = text(describe(backend or self.backend, self.args, src))
        self.assertEqual(src, before)
        for key, val in self.raw.items():
            self.assertEqual(result[key], val)
        self.assertEqual(result["section_status"], "partial")
        return result

    def refuse(self, backend=None):
        r = self.check(backend)
        self.assertNotIn("independent_check", r)
        self.assertIn("unknown", r["warning"])

    def test_three_axes_both_directions(self):
        for axis, total in enumerate([30, 24, 20]):
            for sign in [-1, 1]:
                with self.subTest(axis=axis, sign=sign):
                    at = [23, -10, 4][axis]
                    self.args["params"] = {"plane": ["YZ", "XZ", "XY"][axis], "at": at}
                    self.raw["normal"] = [sign if axis == i else 0 for i in range(3)]
                    self.raw["origin"] = [23, -10, 4]
                    self.calls.clear()
                    r = self.check()["independent_check"]
                    self.assertEqual(r["estimated_sum_mm2"], total)
                    self.assertEqual(r["revision"], 58)
                    self.assertEqual(len(self.calls), 4)

    def test_complete_and_errors_pass_through_without_extra_reads(self):
        for msg in [
            reply({"area_mm2": 2, "unmeasured": []}),
            reply({"area_mm2": 2}),
            {"isError": True},
            {"content": []},
            {"content": [{"text": "not valid"}]},
        ]:
            self.assertIs(describe(self.backend, self.args, msg), msg)
        self.assertFalse(self.calls)

    def test_subtotal_is_preserved_and_not_double_counted(self):
        self.design["bodies"].append({"name": "Other"})
        self.raw.update(bodies=[{"body": "Other", "area_mm2": 27}], area_mm2=27)
        self.assertEqual(self.check()["independent_check"]["estimated_sum_mm2"], 47)
        self.raw["area_mm2"] = 28
        self.refuse()
        self.raw["area_mm2"] = 27
        self.raw["bodies"][0]["body"] = "Part"
        self.refuse()

    def test_exclude_vertices_or_oblique_cuts(self):
        for z in [0, 1, 1.0001, 6.9998, 7, 9]:
            with self.subTest(z=z):
                self.raw["origin"][2] = z
                self.refuse()
        self.raw["origin"][2] = 4
        for normal in [[1, 0, 1], [0, 0, 0], [0, 0, 0.99], [0, 0, True]]:
            with self.subTest(normal=normal):
                self.raw["normal"] = normal
                self.refuse()

    def test_bad_metadata(self):
        for key, value in [
            ("closed", False),
            ("face_types", {"plane": 5, "cylinder": 1}),
            ("notes", ["unfinished"]),
            ("vertices", 9),
            ("edges", 1000),
            ("area_mm2", 148.1),
            ("volume_mm3", 120.1),
            ("name", "Wrong"),
            ("kernel", {"shells": 2}),
            ("volume_mm3", float("inf")),
        ]:
            with self.subTest(key=key):
                orig = self.body.get(key, None)
                self.body[key] = value
                self.refuse()
                self.body[key] = orig
        self.design["units"] = "cm"
        self.refuse()

    def test_bad_edges(self):
        for key, value in [
            ("index", 3),
            ("start", [0, 0, 0]),
            ("mid", [0, 0, 0]),
            ("length", 0),
            ("mid", None),
            ("length", True),
            ("length", float("nan")),
        ]:
            with self.subTest(key=key):
                self.shape = stock()
                self.shape["edges"][0][key] = value
                self.refuse()
        self.shape = stock()
        self.shape["edges"].pop()
        self.refuse()
        self.shape = stock()
        self.shape["body"] = "Other"
        self.refuse()

    def test_cannot_estimate_a_subset(self):
        self.raw["unmeasured"].append({"body": "Unavailable"})
        self.refuse()
        self.raw["unmeasured"] = [self.raw["unmeasured"][0]] * 9
        self.refuse()

    def test_concurrent_edit(self):
        def change(name, **params):
            data = self.backend(name, **params)
            if params.get("command") == "model.edges":
                self.design["revision"] += 1
            return data

        self.refuse(change)

    def test_changed_section(self):
        def race(name, **params):
            if params == self.args:
                return reply({"bodies": [], "unmeasured": []})
            return self.backend(name, **params)

        self.refuse(race)

    def test_unavailable_read_does_not_lose_native_result(self):
        self.refuse(lambda *a, **kw: {"isError": True, "content": []})
        self.refuse(lambda *a, **kw: {"isError": False, "content": [{"text": "bad"}]})


if __name__ == "__main__":
    unittest.main()
