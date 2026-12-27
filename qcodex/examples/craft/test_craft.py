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

    def test_notebook_is_optional_and_never_inherits_approval(self):
        self.pair("word")
        self.install("--approve")
        self.assertEqual(list(self.servers("all")), ["wordcraft"])
        self.invoke(self.bin / "qcodex", "--app", "notebook", "mcp", "list", ok=False)
        runtime = self.home / ".local/share/qcodex/notebook"
        adapter = runtime / "adapter.test"
        adapter.mkdir(parents=True)
        for name in ("source-pin", "notebook.py", "launch.py"):
            (adapter / name).touch()
        (self.bin / "qcodex-notebook").symlink_to(adapter / "launch.py")
        python = runtime / ".venv/bin/python"
        python.parent.mkdir(parents=True)
        python.symlink_to(sys.executable)
        servers = self.servers("all")
        self.assertEqual(set(servers), {"wordcraft", "notebook"})
        self.assertNotIn("default_tools_approval_mode", servers["notebook"])
        self.assertEqual(servers["wordcraft"]["default_tools_approval_mode"], "approve")
        self.assertEqual(
            self.servers("all", "--apps", "notebook"), {"notebook": servers["notebook"]}
        )
        for option in ("--full-tools", "--no-examples"):
            self.assertIn(
                "--no-examples", self.servers("all", option)["notebook"]["args"]
            )
        self.assertEqual(self.servers("word"), {"wordcraft": servers["wordcraft"]})
        self.invoke(
            self.bin / "qcodex",
            "--app",
            "word",
            "--approve-notebook",
            "mcp",
            "list",
            ok=False,
        )
        doc = self.home / "test name.ipynb"
        doc.touch()
        args = json.loads(
            self.invoke(
                self.bin / "qcodex",
                "--app=notebook,word",
                "--open",
                doc,
                "--cell=2",
                "--approve-notebook",
                "--show",
                "mcp",
                "list",
            )
        )
        pair = tomllib.loads("\n".join(args[1:-2:2]))["mcp_servers"]
        self.assertEqual(set(pair), set(servers))
        self.assertEqual(pair["wordcraft"], servers["wordcraft"])
        self.assertEqual(
            pair["notebook"]["args"][-5:], ["--cell", "2", "--open", str(doc), "--show"]
        )
        self.assertEqual(pair["notebook"]["default_tools_approval_mode"], "approve")
        self.assertEqual(self.config.read_bytes(), self.original)
        self.assertEqual(
            json.loads(self.invoke(self.bin / "qcodex", "mcp", "list")), ["mcp", "list"]
        )

    def test_independent_silos_join_combined_menu(self):
        self.pair("word")
        self.install()
        node = self.build / "node"
        node.write_text("#!/bin/sh\nexit 1\n")
        node.chmod(0o700)
        entry = self.build / "index.js"
        entry.write_text("// test fixture\n")
        commands = {
            "photo": [self.build / "wordcraft-cli"],
            "note": [self.build / "wordcraft-cli"],
            "prose": [node, "--entrypoint", entry],
        }
        for app, args in commands.items():
            self.invoke(sys.executable, "-I", HERE / "install_silo.py", app, *args)
        profiles = self.servers("all")
        self.assertEqual(
            set(profiles), {"wordcraft", "photocraft", "notecraft", "prosecraft"}
        )
        for app in commands:
            profile = profiles[app + "craft"]
            self.assertNotIn("default_tools_approval_mode", profile)
            self.assertEqual(self.servers(app), {app + "craft": profile})
            plain = self.servers(app, "--no-examples")[app + "craft"]
            self.assertEqual(plain["command"], profile["args"][4])
            self.assertEqual(plain["args"], profile["args"][5:])
        workspace = self.home / "synthetic workspace"
        workspace.mkdir()
        for app in commands:
            server = self.servers(app, "--workspace", str(workspace), "--approve-silo")[
                app + "craft"
            ]
            self.assertEqual(server["default_tools_approval_mode"], "approve")
            if app == "prose":
                self.assertEqual(server["env"]["PROSECRAFT_OPEN_DIR"], str(workspace))
            else:
                self.assertIn(str(workspace), server["args"])
        self.invoke(
            self.bin / "qcodex-all",
            "--workspace",
            str(workspace),
            "mcp",
            "list",
            ok=False,
        )
        self.assertEqual(self.config.read_bytes(), self.original)
        self.invoke(
            sys.executable, "-I", HERE / "install_silo.py", "photo", node, ok=False
        )
        self.assertTrue((self.bin / "qcodex-photo").is_symlink())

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
