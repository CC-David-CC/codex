"""Prepare a matched GridCraft menu and practice recipe in a new staging folder."""

import argparse
import json
from pathlib import Path


def budget():
    table = [["Item", "Cost"], ["Food", 40], ["Travel", 20], ["Total", "=SUM(B2:B3)"]]
    cell = {"doc": "$doc", "cell": "B4"}
    return {
        "tool": "new_workbook",
        "note": (
            "Use a blank session. Replace $doc with the returned integer doc. If missing, "
            "match the index and title in list_windows. Never use index as an ID. Keep "
            "the same doc even if focus moves. Check B4 for =SUM(B2:B3) and 60 before "
            "saving and after opening. Check the saved path. If alreadyOpen is true "
            "you checked the open copy. Stop on errors, mismatches or ambiguity."
        ),
        "steps": [
            ["agent_folders", {}],
            ["new_workbook", {}],
            ["list_windows", {}],
            ["write_range", {"doc": "$doc", "range": "A1:B4", "values": table}],
            ["get_cell", cell],
            ["save_workbook", {"doc": "$doc", "path": "budget.xlsx"}],
            ["open_workbook", {"path": "budget.xlsx"}],
            ["list_windows", {}],
            ["inspect_workbook", {"doc": "$doc"}],
            ["get_cell", cell],
        ],
    }


def update(menu, practice):
    if menu.get("grid") != practice:
        raise ValueError("The GridCraft menu and practice folder disagree")
    target = [budget()]
    if practice == target:
        return menu
    old = {
        "tool": "new_workbook",
        "note": (
            "Use a blank session. B4 contains a formula and returns 60. Adapt input names "
            "and use returned IDs. Relative names use the project folder. Verify the "
            "actual save path and stop on errors."
        ),
        "steps": [
            [name, {key: val for key, val in args.items() if key != "doc"}]
            for name, args in target[0]["steps"]
            if name not in ("list_windows", "inspect_workbook")
        ],
    }
    if practice != [old]:
        raise ValueError("Expected the original GridCraft budget example")
    return dict(menu, grid=target)


def stage(source, output):
    practice = Path("examples/GridCraft/recipe.json")
    menu = json.loads((source / "recipes.json").read_bytes())
    result = update(menu, json.loads((source / practice).read_bytes()))
    output.mkdir()
    (output / practice).parent.mkdir(parents=True)
    for path, data in [(Path("recipes.json"), result), (practice, result["grid"])]:
        with (output / path).open("x", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
            f.write("\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path, help="Staged desktop launcher folder")
    parser.add_argument("output", type=Path, help="New folder for the two updated files")
    args = parser.parse_args()
    stage(args.source, args.output)
