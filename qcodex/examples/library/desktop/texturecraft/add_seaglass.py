"""Merge the Sea Glass example into a staged QCodex recipes file."""

import argparse
import json
from pathlib import Path

EXAMPLE = Path(__file__).with_name("Sea-Glass") / "recipe.json"


def merge(recipes):
    example = json.loads(EXAMPLE.read_bytes())
    items = recipes.get("texture")
    if not isinstance(items, list) or not any(r.get("tool") == "project_new" for r in items):
        raise ValueError("Expected a TextureCraft menu with the original Swatch example")
    matches = [r for r in items if r.get("tool") == "material_load"]
    if matches and matches != [example]:
        raise ValueError("A different material_load example is already present")
    return recipes if matches else dict(recipes, texture=[*items, example])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path, help="Existing recipes.json")
    parser.add_argument("output", type=Path, help="New file to create")
    args = parser.parse_args()
    result = merge(json.loads(args.source.read_bytes()))
    with args.output.open("x", encoding="utf-8") as out:
        json.dump(result, out, ensure_ascii=False, indent=2)
        out.write("\n")
