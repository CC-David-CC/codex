"""Verify section measurements with the original Tide model from SolidCraft Studio."""

import argparse
import shutil
import sys
import tempfile
from pathlib import Path

if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parent))
from check import checksum, server


def verify(cli, source, flags):
    with tempfile.TemporaryDirectory() as temp:
        root = Path(temp)
        copy = root / "Tide.sc"
        shutil.copyfile(source, copy)
        before = checksum(copy)
        with server(cli, root, *flags) as call:
            info = call("open", path=copy.name)
            assert not info["errors"]

            def snapshot():
                return call(
                    "inspect_design", measure=True, timeline=False, sketches=False
                )

            start = snapshot()
            assert not start["dirty"] and len(start["bodies"]) == 5
            results = []

            def section(plane, at):
                result = call(
                    "execute",
                    command="inspect.section.measure",
                    params={"plane": plane, "at": at},
                )
                assert snapshot() == start
                return result

            for z, subtotal, names, share in [
                (6, 1120, {"Left", "Right"}, 320),
                (20, 740, {"Front", "Back"}, 510),
            ]:
                result = section("XY", z)
                assert result["section_status"] == "partial"
                assert {r["body"] for r in result["unmeasured"]} == names
                assert abs(result["area_mm2"] - subtotal) < 1e-5
                check = result["independent_check"]
                assert check["revision"] == start["revision"]
                assert check["estimated_sum_mm2"] == 1760
                assert {r["body"] for r in check["estimated_bodies"]} == names
                assert all(
                    r["estimated_area_mm2"] == share and r["checked_layers"] == 7
                    for r in check["estimated_bodies"]
                )
                results.append(
                    {
                        "z": z,
                        "subtotal": subtotal,
                        "estimate": check["estimated_sum_mm2"],
                    }
                )
            # Complex comb-shaped sections and cuts on layer boundaries
            # must preserve the partial reading without guessing a total.
            for plane, at in [("XZ", 2.5), ("XY", 44 / 7)]:
                partial = section(plane, at)
                assert partial["section_status"] == "partial" and partial["unmeasured"]
                assert "independent_check" not in partial
                assert "unknown" in partial["warning"]
            vertical = section("XZ", 56)
            assert (
                not vertical.get("unmeasured") and "independent_check" not in vertical
            )
            assert abs(vertical["area_mm2"] - 950) < 1e-6
            # A section through the floor adds its full 102 × 64 mm footprint.
            floor = section("XY", 2)
            assert floor["independent_check"]["estimated_sum_mm2"] == 8288
            assert checksum(copy) == checksum(source) == before
            print(
                {
                    "partial": results,
                    "complete": vertical["area_mm2"],
                    "with_floor": floor["independent_check"]["estimated_sum_mm2"],
                    "history_unchanged": True,
                }
            )


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Run without -O to enable assertions")
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("cli", type=Path)
    p.add_argument("tide", type=Path)
    p.add_argument("--show", action="store_true")
    a = p.parse_args()
    verify(
        a.cli.resolve(strict=True),
        a.tide.resolve(strict=True),
        ["--show"] if a.show else ["--project-only"],
    )
