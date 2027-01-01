"""Compare the menu with the copied prompt and protect custom examples."""

import json
import tempfile
import unittest
from pathlib import Path

from update_budget import budget, stage, update


class BudgetTest(unittest.TestCase):
    def test_menu_matches_the_linked_request(self):
        code = Path(__file__).parents[1].joinpath("linked_steps.js").read_text()
        guides, _ = json.JSONDecoder().raw_decode(code.split("const guides = ", 1)[1])
        calls = []
        for line in guides["gridcraft"]["first"]:
            if line.endswith("}"):
                _, tool, args = line.split(" ", 2)
                calls.append([tool, json.loads(args)])
        self.assertEqual(budget()["steps"], [["agent_folders", {}], *calls])

    def test_custom_or_unmatched_examples_stay_intact(self):
        example = [budget()]
        custom = [dict(budget(), note="Keep this")]
        menu = {"grid": example}
        with self.assertRaises(ValueError):
            update(menu, custom)
        with self.assertRaises(ValueError):
            update({"grid": custom}, custom)
        with self.assertRaises(ValueError):
            update({"grid": example + custom}, example + custom)
        self.assertEqual(menu["grid"], [budget()])

    def test_staging_again_keeps_the_menu_and_the_original(self):
        with tempfile.TemporaryDirectory() as folder:
            source = Path(folder)
            practice = source / "examples/GridCraft/recipe.json"
            practice.parent.mkdir(parents=True)
            menu = {"grid": [budget()], "word": [{"note": "Another example"}]}
            (source / "recipes.json").write_text(json.dumps(menu))
            practice.write_text(json.dumps(menu["grid"]))
            out = source / "output"
            stage(source, out)
            self.assertEqual(json.loads((out / "recipes.json").read_bytes()), menu)
            self.assertEqual(json.loads((out / practice.relative_to(source)).read_bytes()), menu["grid"])
            self.assertEqual(practice.read_text(), json.dumps(menu["grid"]))
            with self.assertRaises(FileExistsError):
                stage(source, out)


if __name__ == "__main__":
    unittest.main()
