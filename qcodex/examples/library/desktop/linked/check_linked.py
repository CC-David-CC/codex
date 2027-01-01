"""Exercise menu discovery using the real staged adapter and recipes, without opening any editor."""

import argparse
import json
import runpy
import sys
from copy import deepcopy
from pathlib import Path
from unittest.mock import patch

import linked_examples as notes


def verify(folder: Path):
    if not __debug__:
        raise RuntimeError("Run the checks without -O")
    if (folder / "linked_examples.py").read_bytes() != Path(
        notes.__file__
    ).read_bytes():
        raise ValueError("The staged notes differ from this copy")
    recipes = json.loads((folder / "recipes.json").read_bytes())
    adapter = runpy.run_path(str(folder / "craft_mcp.py"))
    checked = {}
    for app, example in notes.EXAMPLES.items():
        (recipe,) = (
            item for item in recipes[app] if notes.digest(item) == example.recipe_sha256
        )
        names = set(example.requires) | {name for name, args in recipe["steps"]}
        names.add(recipe["tool"])
        tools = [
            {
                "name": name,
                "description": "Native " + name,
                "inputSchema": {"type": "object"},
            }
            for name in sorted(names)
        ]
        original = deepcopy(tools)

        def discover(available, *, enabled=True, background=False, app=app):
            argv = ["craft_mcp.py", app, "examples"]
            if background:
                argv.append("--headless")
            with patch.object(sys, "argv", argv):
                return adapter["menu"](available, app, None, enabled)

        assert discover(tools, enabled=False) == original
        assert discover(tools, enabled=False, background=True) == original
        plain = discover(tools, background=True)
        assert not any(example.note in tool["description"] for tool in plain)
        expected = deepcopy(plain)
        (entry,) = (tool for tool in expected if tool["name"] == recipe["tool"])
        entry["description"] += " " + example.note
        assert discover(tools) == discover(tools) == expected, app
        assert tools == original
        for missing in names:
            reduced = [item for item in tools if item["name"] != missing]
            assert discover(reduced) == discover(reduced, background=True), (
                app,
                missing,
            )
        changed = dict(recipe, note="An unrelated exercise")
        assert notes.linked_note(app, changed, names) == ""
        assert notes.linked_note("another", recipe, names) == ""
        assert (
            notes.linked_note(app, dict(reversed(list(recipe.items()))), names)
            == " " + example.note
        )
        checked[app] = {"tool": recipe["tool"], "missingToolTrials": len(names)}
    return checked


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "stage", type=Path, help="Your trusted, staged Craft launcher folder"
    )
    print(json.dumps(verify(parser.parse_args().stage), indent=2))
