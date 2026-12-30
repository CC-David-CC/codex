"""Offline integrity checks for the dated, downloadable catalog."""

import io
import json
import unittest
from zipfile import ZipFile

from build import ROOT, build, json_bytes, sha


def contents(blob):
    with ZipFile(io.BytesIO(blob)) as z:
        names = z.namelist()
        if len(names) != len(set(names)) or any(
            n.startswith("/") or ".." in n.split("/") or "\\" in n for n in names
        ):
            raise ValueError("Ambiguous or unsafe download paths")
        return {name: z.read(name) for name in names}


class Catalog(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.files = build()
        cls.records = json.loads(cls.files["records.json"])
        cls.index = json.loads(cls.files["public.json"])

    def test_public_snapshot(self):
        self.assertFalse(self.records["admin"])
        self.assertEqual(len({e["name"] for e in self.records["examples"]}), 18)
        self.assertEqual(len(self.index), 22)
        self.assertEqual(
            len({p["sha256"] for p in self.index.values()}), len(self.index)
        )
        for entry in self.records["examples"]:
            with self.subTest(entry=entry["id"]):
                self.assertTrue(entry["linked"]["passed"])
                self.assertTrue(entry["background"]["passed"])
                self.assertEqual(
                    entry["name"], self.index[entry["profile"]]["application"]
                )
        self.assertTrue(json.loads(build(manager=True)["records.json"])["admin"])

    def test_artifact_links(self):
        projects = contents(self.files["All-projects.zip"])
        guides = contents(self.files["Guides.zip"])
        self.assertEqual(json.loads(guides["public.json"]), self.index)
        self.assertEqual(len(projects), len(self.index))
        self.assertEqual(len(guides), len(self.index) + 1)
        for key, item in self.index.items():
            with self.subTest(guide=key):
                guide = guides[item["guide"]]
                self.assertEqual(sha(guide), item["sha256"])
                self.assertEqual(guide, self.files[item["guide"]])
                archive = projects["Projects/" + key + ".zip"]
                self.assertEqual(sha(archive), item["package_sha256"])
                self.assertEqual(archive, self.files[item["package"]])
                project = contents(archive)
                [root] = {p.split("/")[0] for p in project}
                self.assertEqual(guide, project[root + "/QCodex guide.txt"])
                if root != item["application"]:
                    for path in (f"{root}.sc", f"Compare/{root} changed.sc"):
                        model = project[f"{root}/{path}"]
                        self.assertIn("document.json", contents(model))
                    self.assertTrue(
                        json.loads(project[root + "/Build.json"])["commands"]
                    )

    def test_published_bundle(self):
        # ZIP byte streams may vary with zlib. Check their members and the
        # original manifest so this works with a different local compressor.
        original = contents((ROOT / "QCodex-Examples.zip").read_bytes())
        files = {
            n.removeprefix("Examples and Prefills/"): v for n, v in original.items()
        }
        self.assertEqual(set(files), set(self.files))
        expected = {
            name: sha(value) for name, value in files.items() if name != "SHA256SUMS"
        }
        manifest = {}
        for line in files["SHA256SUMS"].decode().splitlines():
            digest, filename = line.split("  ", 1)
            manifest[filename] = digest
        self.assertEqual(manifest, expected)
        self.assertEqual(files["records.json"], self.published_records())
        for name, blob in files.items():
            with self.subTest(filename=name):
                if name.startswith("examples/"):
                    self.assertEqual(contents(blob), contents(self.files[name]))
                elif name not in {
                    "catalog.js",
                    "records.json",
                    "SHA256SUMS",
                    "public.json",
                    "All-projects.zip",
                    "Guides.zip",
                }:
                    self.assertEqual(sha(blob), sha(self.files[name]))

    def published_records(self):
        snapshot = json.loads((ROOT / "assets" / "snapshot.json").read_bytes())
        for profile in snapshot["profiles"]:
            profile["guide"] = self.files[f"guides/{profile['id']}.txt"].decode()
        return json_bytes(snapshot)


if __name__ == "__main__":
    unittest.main()
