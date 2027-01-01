"""Exercise the installed commands with disposable stub executables, without a model."""

import itertools
import json
import os
import subprocess
import sys
import tempfile
import tomllib
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
APPS = ("word", "pdf", "solid", "grid", "deck")


class GridRecipes(unittest.TestCase):
    def test_keep_the_workbook_through_the_save(self):
        recipes = json.loads((HERE / "recipes.json").read_bytes())["grid"]
        self.assertTrue(recipes)
        for recipe in recipes:
            with self.subTest(example=recipe["note"]):
                steps = recipe["steps"]
                self.assertIn(steps[1][0], ("new_workbook", "open_workbook"))
                self.assertEqual(steps[2], ["list_windows", {}])
                self.assertEqual(steps[-1][0], "save_workbook")
                for name, args in steps[3:]:
                    self.assertEqual(args.get("doc"), "$doc", name)


class Shortcuts(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name) / 'Test "desk" ě'
        self.bin = self.home / ".local/bin"
        self.bin.mkdir(parents=True)
        self.data = self.home / "user data"
        self.env = {
            "HOME": str(self.home),
            "XDG_DATA_HOME": str(self.data),
            "PATH": os.defpath,
        }
        self.config = self.data / "qcodex/codex-home/config.toml"
        self.config.parent.mkdir(parents=True)
        self.original = b'[mcp_servers.other]\ncommand="existing"\n'
        self.config.write_bytes(self.original)
        launcher = self.bin / "qcodex"
        launcher.write_text(
            "#!/usr/bin/python3 -I\nimport json, sys\nprint(json.dumps(sys.argv[1:]))\n"
        )
        launcher.chmod(0o700)
        self.build = self.home / "bin"
        self.build.mkdir()

    def pair(self, *keys):
        for key in keys:
            for suffix in ("craft", "craft-cli"):
                # Never run these placeholders. The installer only checks the paths.
                path = self.build / (key + suffix)
                path.write_text("#!/bin/sh\nexit 1\n")
                path.chmod(0o700)

    def invoke(self, *args, ok=True):
        p = subprocess.run(
            args, check=False, env=self.env, capture_output=True, text=True, timeout=10
        )
        self.assertEqual(p.returncode == 0, ok, p.stderr)
        return p.stdout if ok else p.stderr

    def install(self, *options, ok=True):
        return self.invoke(
            sys.executable, "-I", HERE / "install.py", *options, self.build, ok=ok
        )

    def launch(self, key, *args):
        result = self.invoke(self.bin / ("qcodex-" + key), *args)
        return json.loads(result)

    def servers(self, key, *args):
        argv = self.launch(key, *args, "mcp", "list")
        self.assertEqual(argv[-2:], ["mcp", "list"])
        self.assertTrue(all(x == "-c" for x in argv[:-2:2]))
        return tomllib.loads("\n".join(argv[1:-2:2]))["mcp_servers"]

    def test_all_selections_and_each_individual_command(self):
        self.pair(*APPS)
        self.install("--approve")
        all_servers = self.servers("all")
        self.assertEqual(set(all_servers), {k + "craft" for k in APPS})
        for n in range(1, len(APPS) + 1):
            for keys in itertools.combinations(APPS, n):
                with self.subTest(keys=keys):
                    selected = self.servers("all", "--apps", ",".join(keys))
                    self.assertEqual(
                        selected, {k + "craft": all_servers[k + "craft"] for k in keys}
                    )
        for key in APPS:
            name = key + "craft"
            server = all_servers[name]
            self.assertEqual(self.servers(key), {name: server})
            self.assertTrue(server["args"][1].endswith("/craft_mcp.py"))
            self.assertEqual(server["args"][2:4], [key, "examples"])
            plain = self.servers(key, "--no-examples")[name]
            if key in ("word", "deck", "solid"):
                self.assertEqual(plain["args"][3], "plain")
            server = dict(server, command=server["args"][4], args=server["args"][5:])
            self.assertEqual(server["command"], str(self.build / (name + "-cli")))
            self.assertEqual(server["default_tools_approval_mode"], "approve")
            self.assertEqual(server["env"]["CRAFT_FLAGS"], "AI-MCP")
            registry = Path(server["env"]["CRAFT_MCP_DIR"]) / "apps.json"
            (row,) = json.loads(registry.read_bytes())["apps"]
            self.assertEqual(row["id"], name)
            self.assertEqual(row["args"], server["args"])
            self.assertEqual(row["command"], server["command"])
            folder = self.home / "Documents/ArtCraft/Agents" / row["name"]
            self.assertTrue(folder.is_dir())
            flags = []
            if key == "pdf":
                flags.append("--compact")
            if key in ("word", "pdf"):
                flags.extend(
                    [
                        "--automation-read-root",
                        str(folder),
                        "--automation-write-root",
                        str(folder),
                    ]
                )
            if key == "solid":
                flags.extend(["--allow-path", str(folder), "--require-allow-path"])
            self.assertEqual(server["args"], ["mcp", "--when-closed", "launch", *flags])
        self.assertEqual(self.config.read_bytes(), self.original)
        self.assertEqual(
            json.loads(self.invoke(self.bin / "qcodex", "mcp", "list")), ["mcp", "list"]
        )

    def test_qcodex_app_selector(self):
        self.pair(*APPS)
        self.install("--approve")
        qcodex = self.bin / "qcodex"
        self.assertEqual(
            json.loads(self.invoke(qcodex, "models", "--json")), ["models", "--json"]
        )
        cases = [
            (["word"], {"wordcraft"}),
            (["word,", "deck"], {"wordcraft", "deckcraft"}),
            (["grid,pdf"], {"gridcraft", "pdfcraft"}),
            (["all"], {name + "craft" for name in APPS}),
        ]
        for names, expected in cases:
            with self.subTest(names=names):
                args = json.loads(self.invoke(qcodex, "--app", *names, "mcp", "list"))
                self.assertEqual(args[-2:], ["mcp", "list"])
                self.assertEqual(
                    set(tomllib.loads("\n".join(args[1:-2:2]))["mcp_servers"]), expected
                )
        for names in ([], [""], ["word,word"], ["invalid"]):
            self.invoke(qcodex, "--app", *names, ok=False)
        self.assertEqual(self.config.read_bytes(), self.original)

    def test_existing_base_is_not_replaced(self):
        self.pair("word")
        existing = self.bin / "qcodex-base"
        existing.write_text("keep")
        self.install(ok=False)
        self.assertEqual(existing.read_text(), "keep")
        self.assertFalse((self.bin / "qcodex-word").exists())

    def test_pdf_is_compact_unless_requested(self):
        self.pair("pdf", "deck")
        self.install()
        defaults = self.servers("all")
        self.assertIn("--compact", defaults["pdfcraft"]["args"])
        self.assertNotIn("default_tools_approval_mode", defaults["pdfcraft"])
        pdf = defaults["pdfcraft"]
        pdf["command"], pdf["args"] = pdf["args"][4], pdf["args"][5:]
        defaults["pdfcraft"]["args"].remove("--compact")
        defaults["deckcraft"] = self.servers("deck", "--full-tools")["deckcraft"]
        self.assertEqual(self.servers("all", "--full-tools"), defaults)
        self.assertEqual(
            self.servers("pdf", "--full-tools")["pdfcraft"], defaults["pdfcraft"]
        )
        self.assertIn("--compact", self.servers("pdf")["pdfcraft"]["args"])

    def test_forwarding_and_bad_selections(self):
        self.pair("word")
        self.install()
        leading = ["-m", "my-model", "--thinking=low", "--"]
        trailing = ["exec", "--json", "--", 'a "quoted" prompt $HOME --apps deck']
        argv = self.launch("all", "--apps=word", *leading, *trailing)
        self.assertEqual(argv[: len(leading)], leading)
        self.assertEqual(argv[len(leading)], "-c")
        self.assertEqual(argv[-len(trailing) :], trailing)
        self.assertEqual(self.launch("word", "resume")[-1], "resume")
        self.assertEqual(self.launch("word", "models", "--json"), ["models", "--json"])
        self.assertFalse((self.bin / "qcodex-pdf").exists())
        for args in (
            ["--apps", "pdf"],
            ["--apps="],
            ["--apps", "word,word"],
            ["--apps"],
            ["-m"],
        ):
            self.invoke(self.bin / "qcodex-all", *args, ok=False)

    def test_preview_reinstall_and_conflicts(self):
        self.pair("grid")
        self.install("--dry-run")
        link = self.bin / "qcodex-grid"
        self.assertFalse(link.exists())
        self.assertFalse((self.home / "Documents").exists())
        link.write_text("keep this shortcut")
        self.install(ok=False)
        self.assertEqual(link.read_text(), "keep this shortcut")
        self.assertFalse((self.bin / "qcodex-all").exists())
        link.unlink()
        self.install()
        self.install()
        self.assertEqual(self.config.read_bytes(), self.original)
        self.assertTrue(link.is_symlink())
        self.install("--approve", ok=False)
        self.assertNotIn(
            "default_tools_approval_mode", self.servers("grid")["gridcraft"]
        )

    def test_incomplete_pair_and_existing_global_server(self):
        self.pair("solid")
        gui = self.build / "solidcraft"
        gui.chmod(0o600)
        self.install(ok=False)
        gui.chmod(0o700)
        data = self.original + b'[mcp_servers.wordcraft]\ncommand="other"\n'
        self.config.write_bytes(data)
        self.assertIn("wordcraft", self.install(ok=False))
        self.assertEqual(self.config.read_bytes(), data)
        self.assertFalse((self.bin / "qcodex-solid").exists())

    def test_fork_references(self):
        rows = (HERE / "sources.tsv").read_text().splitlines()
        self.assertEqual(len(rows), len(APPS))
        for app, row in zip(APPS, rows, strict=True):
            name, commit, remote = row.split("\t")
            self.assertEqual(name.lower(), app + "craft")
            self.assertRegex(commit, r"^[a-f0-9]{40}$")
            self.assertEqual(
                remote, "https://github.com/CC-David-CC/" + name.lower() + ".git"
            )


if __name__ == "__main__":
    unittest.main()
