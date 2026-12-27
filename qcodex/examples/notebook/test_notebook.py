import json
import tempfile
import unittest
from pathlib import Path

import nbformat
from notebook import Session, invoke, load, scratch, tools
from playwright.sync_api import Error, sync_playwright


def existing():
    data = scratch()
    code = data["cells"][0]
    code.update(source="values = [5, 10, 15]\nprint(sum(values) / 0)")
    data["cells"] = [
        {
            "cell_type": "markdown",
            "source": "# Weekly report",
            "id": "heading",
            "metadata": {},
        },
        code,
        dict(code, id="keep", source="print('Keep me')"),
    ]
    return data


class TestNotebook(unittest.TestCase):
    def test_menu(self):
        a, b = tools(), tools(False)
        self.assertEqual(len(a), 8)
        self.assertNotEqual(a[0]["description"], b[0]["description"])
        for with_example, plain in zip(a, b, strict=True):
            self.assertTrue(
                with_example["description"].startswith(plain["description"])
            )
            with_example["description"] = plain["description"]
        self.assertEqual(a, b)

    def test_project(self):
        with sync_playwright() as pw, tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            s = Session(pw, existing(), 1, out=root)

            def call(name, **args):
                return invoke(s, name, args)

            try:
                with self.assertRaises(Error):
                    call("read_cell", position=1)
                self.assertEqual(call("read_cell", position=2)["cell"], 2)
                call("read_cell", position=3)
                with self.assertRaises(Error):
                    call("write_cell", position=2, source="wrong cell")
                with self.assertRaises(ValueError):
                    call("write_cell", source="missing position")
                self.assertEqual(call("read_cell")["source"], "print('Keep me')")
                call("read_cell", position=2)
                for bad in (0, -1, True, 1.5, "2"):
                    with self.assertRaises(ValueError):
                        call("read_cell", position=bad)
                with self.assertRaises(Error):
                    call("insert_cell", position=5, source="a=4")
                call("write_cell", position=2, source="a=3")
                call("insert_cell", position=4, source="print(a*2)")
                call("insert_cell", position=3, source="a += 1")
                self.assertEqual(
                    call("list_cells")["cells"][3]["preview"], "print('Keep me')"
                )
                result = call("run_all")
                self.assertEqual(result["results"][-1]["text"], "8\n")
                call("read_cell", position=2)
                call(
                    "write_cell",
                    position=2,
                    source="# a is undefined in a clean kernel",
                )
                failure = call("run_all")
                self.assertEqual(failure["cell"], 3)
                self.assertIn("NameError", failure["results"][-1]["text"])
                call("save_copy", filename="failed.ipynb")
                self.assertEqual(
                    load(root / "failed.ipynb", 1)["cells"][4]["outputs"], []
                )
                call("read_cell", position=2)
                call("write_cell", position=2, source="a=10")
                self.assertEqual(call("run_all")["results"][-1]["text"], "22\n")
                call("save_copy", filename="ok.ipynb")
                c = load(root / "ok.ipynb", 1)["cells"]
                self.assertEqual(c[0]["source"], "# Weekly report")
                self.assertEqual(c[4]["outputs"][0]["text"], "22\n")
            finally:
                s.browser.close()

    def test_editor(self):
        with sync_playwright() as pw, tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            path = root / "source.ipynb"
            source = json.dumps(existing())
            path.write_text(source)
            with self.assertRaises(ValueError):
                load(path, 0)
            s = Session(pw, load(path, 1), 1, out=root)

            def call(name, **args):
                return invoke(s, name, args)

            try:
                with self.assertRaises(Error):
                    call("run_cell")
                self.assertEqual(call("read_cell")["cell"], 2)
                self.assertEqual(call("run_cell")["status"], "error")
                self.assertIn("ZeroDivisionError", call("read_output")["text"])
                call(
                    "write_cell",
                    position=2,
                    source="values=[5,10,15]\nprint(sum(values)/len(values))",
                )
                with self.assertRaises(Error):
                    call("read_output")
                self.assertEqual(call("run_cell")["status"], "completed")
                self.assertEqual(call("read_output")["text"], "10.0\n")
                # Simulate a collaborator changing the current cell through Jupyter's editor model.
                s.page.frames[1].evaluate(
                    """() => window.jupyterapp.shell.currentWidget.content.activeCell.model.sharedModel.setSource('print(123)')"""
                )
                for name, args in [
                    ("write_cell", {"position": 2, "source": "print(99)"}),
                    ("run_cell", {}),
                    ("save_copy", {"filename": "wrong.ipynb"}),
                ]:
                    with self.assertRaises(Error):
                        call(name, **args)
                self.assertEqual(call("read_cell")["source"], "print(123)")
                call("run_cell")
                self.assertEqual(call("read_output")["text"], "123\n")
                for bad in ["../other.ipynb", "/tmp/a.ipynb", "bad.py"]:
                    with self.assertRaises(ValueError):
                        call("save_copy", filename=bad)
                with self.assertRaises(ValueError):
                    call("run_cell", source="print(3)")
                call("save_copy", filename="finished.ipynb")
                with self.assertRaises(FileExistsError):
                    call("save_copy", filename="finished.ipynb")
                saved = load(root / "finished.ipynb", 1)
                nbformat.validate(saved)
                c = saved["cells"]
                self.assertEqual(c[0]["source"], "# Weekly report")
                self.assertEqual(c[1]["outputs"][0]["text"], "123\n")
                self.assertEqual(c[2]["source"], "print('Keep me')")
                self.assertEqual(path.read_text(), source)
                self.assertFalse((root / "wrong.ipynb").exists())
                call(
                    "write_cell",
                    position=2,
                    source="import asyncio\nawait asyncio.sleep(5)\nprint('done')",
                )
                self.assertEqual(call("run_cell")["status"], "running")
                s.page.wait_for_timeout(1800)
                self.assertEqual(call("read_output")["text"], "done\n")
                call("write_cell", position=2, source="print('x' * 6100)")
                call("run_cell")
                result = call("read_output")
                self.assertTrue(result["truncated"])
                self.assertEqual(len(result["text"]), 6000)
                with self.assertRaises(ValueError):
                    call("write_cell", position=2, source="x" * 6001)
            finally:
                s.browser.close()


if __name__ == "__main__":
    unittest.main()
