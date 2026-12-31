"""Reproduce the DXF-to-part exercise with the compact desktop profile."""

import argparse
import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parent))
from check import checksum, server

HERE = Path(__file__).resolve().parent / "from-pdf"


def verify(cli):
    with tempfile.TemporaryDirectory(prefix="Drawing check ") as temp:
        parent = Path(temp).resolve()
        root = parent / "Drafts 桜"
        root.mkdir()
        plan = root / "Plan.dxf"
        other = parent / "Outside.dxf"
        shutil.copyfile(HERE / "Plan.dxf", plan)
        shutil.copyfile(plan, other)
        original = checksum(plan)
        review, prepared, plate = [
            root / (name + ".sc") for name in ("Review", "Prepared", "Plate")
        ]
        with server(cli, parent, "--workspace", str(root), "--project-only") as call:

            def command(cmd, **params):
                return call("execute", command=cmd, params=params)

            def reopen(file):
                before = command("document.list")
                result = call("open", path=file.name)
                assert result["already_open"] and not result["reloaded"]
                assert result["document_id"] == before["active_document_id"]
                assert command("document.list") == before
                disk = result["disk_check"]
                assert disk["status"] == "opened" and disk["read_only"]
                assert disk["features"] == result["features"] and not disk["errors"]

            def draw():
                return call(
                    "execute",
                    command="sketch.inspect",
                    params={"sketch": "Drawing"},
                    curve_offset=0,
                )

            def labels(revision):
                page = call(
                    "execute",
                    command="sketch.inspect",
                    params={"sketch": "Text"},
                    label_offset=0,
                )
                assert len(page["labels"]) == page["total_labels"] == 8
                (row,) = [s for s in page["labels"] if s.get("text") == revision]
                return row["id"]

            before = command("document.list")
            for name in (str(other), "Missing.dxf", "Plan.pdf"):
                call("import_dxf", path=name, rejected=True)
                assert command("document.list") == before
            result = call("import_dxf", path=plan.name, title="Drawing review")
            assert (
                result["document_id"] == command("document.list")["active_document_id"]
            )
            assert (
                result["curves"] == 26 and result["texts"] == 8 and not result["saved"]
            )
            assert any("HATCH" in w for w in result["warnings"])
            assert result["text_sketch"] != result["sketch"]
            assert not list(root.glob("*.sc"))
            automatic = command("sketch.inspect", sketch="Text")
            assert automatic["geometry_omitted"] and len(json.dumps(automatic)) < 3000
            raw = call(
                "execute",
                command="sketch.inspect",
                params={"sketch": "Text"},
                raw_sketch=True,
            )
            assert len(raw["links"]) == 8 and len(raw["curves"]) > 900
            link = labels("REV B")
            command("sketch.edit", sketch="Text")
            command("sketch.edit_text", link=link, text="REV C")
            command("sketch.finish")
            call("save", path=review.name)
            first = checksum(review)
            reopen(review)
            assert labels("REV C")
            drawing = draw()
            assert drawing["total_curves"] == 26 and drawing["next_offset"] is None
            assert drawing["construction_count"] == 0
            guides = drawing["page_lines_off_outline"]
            assert len(guides) == 14
            command("sketch.edit", sketch="Drawing")
            command("sketch.construction", curves=guides, value=True)
            command("sketch.finish")
            call("save", path=prepared.name)
            middle = checksum(prepared)
            reopen(prepared)
            drawing = draw()
            assert drawing["construction_count"] == 14 and drawing["profile_count"] == 3
            assert drawing["largest_profile"]["opening_count"] == 2
            command(
                "solid.extrude",
                sketch="Drawing",
                profiles=[{"point": [106, 122]}],
                distance=6,
                operation="new",
                body_name="Plate",
            )
            call("save", path=plate.name)
            reopen(plate)
            result = call("measure")
            assert labels("REV C") and result["body_count"] == 1
            check = result["plate_check"]
            assert check["status"] == "verified"
            assert check["sketch_openings"] == check["matching_through_walls"] == 2
            assert abs(check["measured_volume_mm3"] - 41842.8319736) < 0.0001
            command("sketch.export_dxf", sketch="Drawing", path="Geometry.dxf")
            assert (root / "Geometry.dxf").stat().st_size > 100
            assert not (parent / "Geometry.dxf").exists()
            # The same dimensions with every region filled must never pass.
            unchanged = checksum(plate)
            call("open", path=prepared.name)
            command(
                "solid.extrude",
                sketch="Drawing",
                profiles="all",
                distance=6,
                operation="new",
                body_name="Filled",
            )
            call("save", path="Filled.sc")
            reopen(root / "Filled.sc")
            prior = command("document.inspect")
            for summary in (True, False):
                check = call("measure", summary=summary)["plate_check"]
                assert check["status"] == "mismatch"
                assert (
                    check["sketch_openings"] == 2
                    and check["matching_through_walls"] == 0
                )
                assert abs(check["measured_volume_mm3"] - 43200) < 0.0001
                assert abs(check["expected_volume_mm3"] - 41842.8319736) < 0.0001
            assert command("document.inspect") == prior and checksum(plate) == unchanged
            assert checksum(review) == first and checksum(prepared) == middle
            assert checksum(plan) == checksum(other) == original
        subprocess.run(
            [
                sys.executable,
                "-B",
                HERE / "verify.py",
                "--cli",
                cli,
                "--review",
                review,
                "--prepared",
                prepared,
                "--plate",
                plate,
            ],
            check=True,
            timeout=240,
        )
        print(
            "PASS independent reopen, separate labels, sketch preparation and optional extrusion"
        )


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Run without -O to enable assertions")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("cli", type=Path)
    verify(parser.parse_args().cli.expanduser().resolve(strict=True))
