"""Offline integrity checks for the dated, downloadable catalog."""

import base64
import io
import json
import re
import unittest
from urllib.parse import unquote
from zipfile import ZipFile

from build import ROOT, build, json_bytes, pack, project_bundle, sha
from desktop.public_guides import desktop_text


def contents(blob):
    with ZipFile(io.BytesIO(blob)) as z:
        names = z.namelist()
        if len(names) != len(set(names)) or any(
            n.startswith("/") or ".." in n.split("/") or "\\" in n for n in names
        ):
            raise ValueError("Ambiguous or unsafe download paths")
        return {name: z.read(name) for name in names}


class PDFKit(unittest.TestCase):
    def test_reference_drawings_match_the_offline_checker_and_download(self):
        folder = ROOT / "desktop/cadcraft/Check-a-PDF"
        stored = contents(folder.with_suffix(".zip").read_bytes())
        files = {
            name.removeprefix("Check a PDF/"): data for name, data in stored.items()
        }
        for name, data in files.items():
            self.assertEqual(stored["Check a PDF/" + name], data)
            self.assertEqual((folder / name).read_bytes(), data)
        self.assertEqual(
            files["SHA256SUMS"].decode(),
            "".join(
                f"{sha(files[n])}  {n}\n" for n in sorted(files) if n != "SHA256SUMS"
            ),
        )
        _, lessons, downloads = files["lessons.js"].decode().splitlines()
        cases = json.loads(lessons.removeprefix("const lessons = ").removesuffix(";"))
        embedded = json.loads(
            downloads.removeprefix("const exampleFiles = ").removesuffix(";")
        )
        self.assertEqual(
            {k: base64.b64decode(v, validate=True) for k, v in embedded.items()},
            {n: v for n, v in files.items() if "/" in n},
        )
        self.assertEqual([c["id"] for c in cases], ["Both", "Shelf", "Notes", "Scan"])
        for case in cases:
            for mode in ("Desktop", "WebOS"):
                self.assertEqual(
                    case[mode], files[f"{mode}/{case['id']}.txt"].decode().strip()
                )
            self.assertEqual(case["Desktop"], case["WebOS"].replace("Documents/", ""))
            if case["id"] == "Scan":
                self.assertIsNone(case["output"])
                self.assertEqual(case["expected"], [])
                continue
            lines = files["Expected/" + case["output"]].decode("utf-8-sig").splitlines()
            pairs = [[int(k), v] for k, v in zip(lines[::2], lines[1::2], strict=True)]
            first = pairs.index([2, "ENTITIES"]) + 1
            records = []
            for pair in pairs[first : pairs.index([0, "ENDSEC"], first)]:
                if pair[0] == 0:
                    records.append([])
                records[-1].append(pair)
            self.assertEqual(case["expected"], records)


class Catalog(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.files = build()
        cls.records = json.loads(cls.files["records.json"])
        cls.index = json.loads(cls.files["public.json"])

    def test_prism_download_matches_inputs_and_offline_copies(self):
        folder = ROOT / "desktop/solidcraft/prism"
        files = contents(self.files["workshops/Prism-0.79.zip"])
        expected = {
            "Prism/" + file.relative_to(folder).as_posix(): file.read_bytes()
            for file in folder.rglob("*")
            if file.is_file() and "__pycache__" not in file.parts
        }
        self.assertEqual(set(files), set(expected))
        for name, data in files.items():
            self.assertEqual(sha(data), sha(expected[name]), name)

        def script(name, prefix):
            data = files["Prism/" + name].decode().strip()
            self.assertTrue(data.startswith(prefix) and data.endswith(";"))
            return json.loads(data[len(prefix) : -1])

        designs = script("designs.js", "const originalFiles=")
        self.assertEqual(
            set(designs), {"Prism.sc", "Reference/Ready.sc", "Reference/Apricot.sc"}
        )
        for name, blob in designs.items():
            self.assertEqual(
                base64.b64decode(blob, validate=True), files["Prism/" + name]
            )
        texts = {
            "guide": "Guide",
            "turn": "Turn",
            "fit": "Try-it",
            "inspect": "Inspect",
            "power": "Power",
        }
        self.assertEqual(
            script("requests.js", "const workshop="),
            {
                key: files[f"Prism/{name}.txt"].decode().strip()
                for key, name in texts.items()
            },
        )
        for state in ("Start", "Forward", "Apricot"):
            for angle in ("top", "iso"):
                image = files[f"Prism/Views/{state}-{angle}.png"]
                self.assertEqual(image[:8], b"\x89PNG\r\n\x1a\n")

    def test_solidcraft_workshop_guides(self):
        practice = json.loads(self.files["workshops.json"])
        guides = contents(self.files["Guides.zip"])
        by_id = {project["id"]: project for project in practice["workshops"]}
        profiles = {item["id"]: item for item in practice["profiles"]}
        self.assertEqual(
            set(profiles),
            {
                "solidcraft.atlas",
                "solidcraft.cove",
                "solidcraft.meridian",
                "solidcraft.prism",
            },
        )
        self.assertFalse(profiles.keys() & self.index.keys())
        for key, item in profiles.items():
            with self.subTest(key=key):
                project = by_id[item["workshop"]]
                self.assertEqual(project["apps"], [item["app"]])
                self.assertEqual(
                    item["release"], "0.79.0" if key == "solidcraft.prism" else "0.78.0"
                )
                files = contents(self.files[project["file"]])
                (original,) = (v for k, v in files.items() if k.endswith("/Guide.txt"))
                blob = original.decode().strip().encode()
                self.assertEqual(sha(blob), item["sha256"])
                self.assertEqual(len(blob), item["bytes"])
                self.assertEqual(item["guide"].encode(), blob)
                self.assertEqual(self.files[f"guides/{key}.txt"], blob)
                for kind in ("desktop", "guides"):
                    self.assertEqual(guides[f"{kind}/{key}.txt"], blob)
                self.assertIn(self.files[project["preview"]], files.values())
                for task in project["tasks"]:
                    self.assertEqual(task["guide"], key)
                    self.assertEqual(
                        task["command"], f"QCODEX_GUIDE={key} qcodex --app solid"
                    )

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
        practice = json.loads(self.files["workshops.json"])
        self.assertEqual(
            set(projects),
            {"Projects/" + key + ".zip" for key in self.index}
            | {row["file"] for row in practice["workshops"]},
        )
        self.assertEqual(
            {file for file in guides if file.startswith("guides/")},
            {item["guide"] for item in self.index.values()}
            | {f"guides/{item['id']}.txt" for item in practice["profiles"]},
        )
        self.assertEqual(guides["workshops.json"], self.files["workshops.json"])
        self.assertEqual(
            guides["desktop/cadcraft-solidcraft.txt"].decode(), practice["paired"]
        )
        catalog = self.files["catalog.js"].decode().splitlines()
        self.assertEqual(
            json.loads(catalog[0].removeprefix("const RECORDS=")[:-1]).encode(),
            self.files["records.json"],
        )
        source = json.loads(catalog[2].removeprefix("const PRACTICE=")[:-1])
        copies = source.pop("desktopGuides")
        self.assertEqual(source, practice)
        profiles = self.records["profiles"] + practice["profiles"]
        self.assertEqual(set(copies), {item["id"] for item in profiles})
        for item in profiles:
            key = item["id"]
            with self.subTest(guide=key):
                launched = desktop_text(item, notes=practice["notes"])
                self.assertEqual(guides[f"desktop/{key}.txt"].decode(), launched)
                self.assertEqual(copies[key], launched)
                self.assertEqual(guides[f"guides/{key}.txt"].decode(), item["guide"])
                if key.startswith("solidcraft.") and "0.77.0" in item["release"]:
                    self.assertIn("SolidCraft 0.77.0", item["guide"])
                    self.assertNotIn("SolidCraft 0.77.0", launched)
        for row in practice["workshops"]:
            for task in row["tasks"]:
                if task["example"]:
                    filename = f"worked-examples/{row['id']}/{task['title']}.txt"
                    self.assertEqual(guides[filename].decode(), task["example"])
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

    def test_solid_workshop_offline_downloads(self):
        archive = contents(self.files["workshops/From-PDF.zip"])
        files = {name.split("/", 1)[1]: data for name, data in archive.items()}
        links = re.findall(
            r'<a [^>]*href="([^"]+)" download', files["index.html"].decode()
        )
        payload = json.loads(files["files.js"].decode().split("const examples=", 1)[1])
        self.assertIn("Full%20menu.txt", links)
        self.assertEqual(set(links), set(payload))
        for url in links:
            with self.subTest(download=url):
                self.assertEqual(
                    base64.b64decode(payload[url], validate=True), files[unquote(url)]
                )

    def test_extract_all_projects(self):
        projects = contents(self.files["All-projects.zip"])
        self.assertEqual(len(projects), 31)
        folders = set()
        for name, archive in projects.items():
            with self.subTest(project=name):
                (folder,) = {p.split("/")[0] for p in contents(archive)}
                self.assertNotIn(folder.casefold(), folders)
                folders.add(folder.casefold())
        for title in ("CADCraft - PDF to DXF", "SolidCraft - PDF to sketch"):
            self.assertIn(title.casefold(), folders)

    def test_reject_conflicting_projects(self):
        for folder in ("From PDF", "from pdf", "FROM PDF"):
            with (
                self.subTest(folder=folder),
                self.assertRaisesRegex(ValueError, "both extract into"),
            ):
                project_bundle(
                    {
                        "cad.zip": pack({"From PDF/index.html": b"cad"}),
                        "solid.zip": pack({folder + "/verify.py": b"solid"}),
                    }
                )
        for entries in (
            {"Shelf/readme": b"", "Shelf/README": b""},
            {"Shelf /file.txt": b""},
            {"Shelf/../file.txt": b""},
            {"Shelf/index.html": b"", "Other/verify.py": b""},
        ):
            with self.subTest(names=entries.keys()), self.assertRaises(ValueError):
                project_bundle({"example.zip": pack(entries)})

    def test_workshops(self):
        from desktop import public_guides

        info = json.loads(self.files["workshops.json"])
        self.assertEqual(info["paired"], public_guides.DRAWING_GUIDE)
        self.assertEqual(info["notes"], public_guides.NATIVE_HINTS)
        slides = info["workshops"]
        self.assertEqual(len({x["id"] for x in slides}), 9)
        self.assertEqual(sum(len(x["tasks"]) for x in slides), 23)
        extracted = contents(self.files["All-projects.zip"])
        for project in slides:
            with self.subTest(project=project["id"]):
                archive = self.files[project["file"]]
                self.assertEqual(sha(archive), project["sha256"])
                self.assertEqual(archive, extracted[project["file"]])
                self.assertEqual(len(archive), project["size"])
                if project["preview"]:
                    self.assertTrue(
                        self.files[project["preview"]].startswith(b"\x89PNG")
                    )
                raw = contents(archive)
                names = {key.split("/", 1)[1] for key in raw}
                instructions = {
                    b.decode().strip() for k, b in raw.items() if k.endswith(".txt")
                }
                for task in project["tasks"]:
                    self.assertIn(task["prompt"], instructions)
                    if task["full"]:
                        self.assertIn(task["full"], instructions)
                    if task["input"]:
                        self.assertIn(task["input"], names)
                    if task["example"]:
                        self.assertIn(task["example"].strip(), instructions)
                    self.assertTrue(task["check"])
        pair = next(x for x in slides if x["id"] == "pdf-sketch")
        self.assertEqual(pair["tasks"][0]["command"], "qcodex --apps cad,solid")
        self.assertEqual(pair["tasks"][0]["input"], "Shelf.pdf")
        (full,) = (
            task["full"]
            for project in slides
            for task in project["tasks"]
            if task["full"]
        )
        self.assertEqual(full, pair["tasks"][0]["full"])
        self.assertIn("sketch.insert_dxf", full)
        self.assertIn("run_script", full)
        self.assertIn("already_open", full)
        self.assertNotIn("import_dxf", full)
        self.assertEqual(
            full,
            contents(self.files["Guides.zip"])[
                "desktop/cadcraft-solidcraft-full-request.txt"
            ].decode(),
        )
        self.assertEqual(
            full,
            (ROOT / "desktop/solidcraft/from-pdf/Full menu.txt").read_text().strip(),
        )

    def test_download_checksum_in_readme(self):
        archive = ROOT / "QCodex-Examples.zip"
        readme = (ROOT / "README.md").read_text(encoding="utf-8")
        self.assertIn(f"SHA-256 `{sha(archive.read_bytes())}`", readme)

    def test_manager_preparation_from_release(self):
        import shutil
        import subprocess
        import sys
        import tempfile
        from pathlib import Path

        with tempfile.TemporaryDirectory() as d:
            temp = Path(d)
            (temp / "desktop").mkdir()
            shutil.copyfile(ROOT / "QCodex-Examples.zip", temp / "QCodex-Examples.zip")
            for file in ("prepare.py", "guide_manager.py", "public_guides.py"):
                shutil.copyfile(ROOT / "desktop" / file, temp / "desktop" / file)
            subprocess.run(
                [sys.executable, "-B", temp / "desktop/prepare.py"],
                check=True,
                cwd=temp,
                capture_output=True,
                timeout=60,
            )
            ui = temp / "build/desktop/manager"
            records = json.loads((ui / "records.json").read_bytes())
            self.assertTrue(records["admin"])
            self.assertEqual(
                (ui / "workshops.json").read_bytes(), self.files["workshops.json"]
            )
            self.assertIn(b"const PRACTICE=", (ui / "catalog.js").read_bytes())
            shipped = contents((ROOT / "QCodex-Examples.zip").read_bytes())
            downloads = contents(shipped["Examples and Prefills/All-projects.zip"])
            for item in json.loads(self.files["workshops.json"])["workshops"]:
                self.assertEqual(sha(downloads[item["file"]]), item["sha256"])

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
