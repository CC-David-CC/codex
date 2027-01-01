"""Check TextureCraft's optional MaterialCraft paths in a trusted Linux launcher."""

import argparse
import copy
import json
import os
import runpy
import sys
import tempfile
import tomllib
import unittest
from pathlib import Path
from unittest.mock import patch

CLI, EDITOR = "MATERIALCRAFT_CLI", "MATERIALCRAFT"
TEXTURE, MATERIAL = "texturecraft", "materialcraft"


class CompanionTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="Linked material – ")
        self.addCleanup(self.temp.cleanup)
        root = Path(self.temp.name)
        self.cli, self.editor = root / "materialcraft-cli", root / "materialcraft"
        for binary in (self.cli, self.editor):
            binary.touch(mode=0o700)
        self.paths = {CLI: str(self.cli), EDITOR: str(self.editor)}
        self.servers = {name: copy.deepcopy(profiles[name]) for name in (TEXTURE, MATERIAL)}
        self.servers[MATERIAL]["command"] = str(self.cli)
        self.servers[MATERIAL].setdefault("env", {})["MATERIALCRAFT_DATA_DIR"] = self.temp.name
        self.servers[MATERIAL]["env"].pop("CRAFT_MCP_DIR", None)
        env = self.servers[TEXTURE].setdefault("env", {})
        scope = patch.dict(os.environ, {"XDG_CONFIG_HOME": str(root), "HOME": str(root)})
        scope.start()
        self.addCleanup(scope.stop)
        for name in (CLI, EDITOR, "MATERIALCRAFT_DATA_DIR"):
            os.environ.pop(name, None)
            env.pop(name, None)

    def settings(self, *flags, apps=None):
        command = "qcodex-texture"
        if apps:
            command = "qcodex-all"
            flags = ("--apps", apps, *flags)
        before = copy.deepcopy(self.servers)
        args = launcher(command, [*flags, "exec"], self.servers)
        self.assertEqual(before, self.servers)
        settings = {}
        for arg in args[1:-1:2]:
            settings.update(tomllib.loads(arg).get("mcp_servers", {}))
        expected = {name + "craft" for name in (apps or "texture").split(",")}
        self.assertEqual(set(settings), expected)
        return settings

    def expect_paths(self, expected, *flags, apps=None):
        server = self.settings(*flags, apps=apps)[TEXTURE]
        env = server.get("env", {})
        self.assertEqual({key: env[key] for key in (CLI, EDITOR) if key in env}, expected)
        return server

    def test_companion_preserves_tools_roots_and_approvals(self):
        for flags in ([], ["--headless"], ["--full-tools"], ["--project-only"],
                      ["--ask"], ["--no-examples"], ["--workspace", self.temp.name]):
            for apps in (None, "texture"):
                with self.subTest(flags=flags, apps=apps):
                    result = self.expect_paths(self.paths, *flags, apps=apps)
                    self.assertEqual(result["env"].pop("MATERIALCRAFT_DATA_DIR"), self.temp.name)
                    for key in self.paths:
                        result["env"].pop(key)
                    companion = self.servers.pop(MATERIAL)
                    solo = self.expect_paths({}, *flags, apps=apps)
                    self.servers[MATERIAL] = companion
                    self.assertEqual(result, solo)
                    if "--ask" in flags:
                        self.assertEqual(result["default_tools_approval_mode"], "prompt")
                    if "--project-only" in flags:
                        args = result["args"]
                        self.assertIn("--headless", args)
                        for key in ("--automation-read-root", "--automation-write-root"):
                            self.assertEqual(args[args.index(key) + 1], str(Path.cwd().resolve()))

    def test_explicit_pair_and_material_only(self):
        for apps in ("texture,material", "material,texture", "material"):
            with self.subTest(apps=apps):
                servers = self.settings(apps=apps)
                self.assertTrue(self.paths.keys().isdisjoint(servers[MATERIAL]["env"]))
                if TEXTURE in servers:
                    for key in self.paths:
                        self.assertEqual(servers[TEXTURE]["env"][key], self.paths[key])

    def test_editor_finds_its_own_preferences(self):
        key = "MATERIALCRAFT_DATA_DIR"
        companion = self.servers[MATERIAL]["env"]
        companion[key] = self.temp.name
        self.assertEqual(self.settings()[TEXTURE]["env"].get(key), self.temp.name)
        for data in ("relative", str(self.cli), None):
            companion[key] = data
            self.assertNotIn(key, self.settings()[TEXTURE]["env"])
        companion[key] = self.temp.name
        os.environ[EDITOR] = "/other/editor"
        self.assertNotIn(key, self.settings()[TEXTURE]["env"])
        os.environ[key] = "/other/settings"
        self.assertEqual(self.settings()[TEXTURE]["env"].get(key), "/other/settings")
        self.servers[TEXTURE]["env"][key] = "/override/settings"
        self.assertEqual(self.settings()[TEXTURE]["env"].get(key), "/override/settings")

    def test_window_uses_only_the_existing_material_registry(self):
        root = Path(self.temp.name)
        original = self.servers[TEXTURE]["env"]["CRAFT_MCP_DIR"]
        registry, config = root / "Empty registry", root / "Settings"
        registry.mkdir()
        self.servers[MATERIAL]["env"].update(CRAFT_MCP_DIR=str(registry), XDG_CONFIG_HOME=str(config))
        env = self.settings()[TEXTURE]["env"]
        helper = folder / "material_window.py"
        self.assertEqual(env[EDITOR], str(helper))
        self.assertEqual(env["CRAFT_MCP_DIR"], original)
        self.assertEqual(env["QCODEX_MATERIALCRAFT_REGISTRY"], str(registry))
        self.assertEqual(env["QCODEX_MATERIALCRAFT_EDITOR"], str(self.editor))
        args = [str(helper), str(root / "Sea Glass.mcraft")]
        with patch.dict(os.environ, env), patch.object(sys, "argv", args), patch.object(os, "execv") as run:
            runpy.run_path(str(helper), run_name="__main__")
            run.assert_called_once_with(self.editor, [str(self.editor), args[1]])
            self.assertEqual(os.environ["CRAFT_MCP_DIR"], str(registry))
            self.assertEqual(os.environ["XDG_CONFIG_HOME"], str(config))
            self.assertEqual(os.environ[EDITOR], str(self.editor))
        self.assertEqual(list(registry.iterdir()), [])
        self.expect_paths(self.paths, "--headless")
        os.environ[EDITOR] = str(self.editor)
        direct = self.expect_paths(self.paths)
        self.assertNotIn("QCODEX_MATERIALCRAFT_REGISTRY", direct["env"])

    def test_explicit_overrides_are_independent(self):
        os.environ[CLI] = "/custom cli"
        os.environ[EDITOR] = ""
        self.expect_paths({CLI: "/custom cli", EDITOR: str(self.editor)})
        os.environ[EDITOR] = "/custom UI"
        self.servers[TEXTURE]["env"][CLI] = "/profile cli"
        self.expect_paths({CLI: "/profile cli", EDITOR: "/custom UI"})
        self.servers[TEXTURE]["env"][EDITOR] = "/profile UI"
        self.expect_paths({CLI: "/profile cli", EDITOR: "/profile UI"})
        self.servers.pop(MATERIAL)
        self.servers[TEXTURE]["env"].pop(CLI)
        self.expect_paths({CLI: "/custom cli", EDITOR: "/profile UI"})

    def test_partial_installation(self):
        self.editor.chmod(0o600)
        self.expect_paths({CLI: str(self.cli)})
        self.cli.unlink()
        self.expect_paths({})
        self.editor.chmod(0o700)
        self.cli.mkdir()
        self.expect_paths({EDITOR: str(self.editor)})
        self.editor.unlink()
        self.expect_paths({})

    def test_headless_paths_are_reported_without_changing_access(self):
        empty = dict(read_folder=None, write_folder=None, note="This session has no agent folders: …")
        roots = ["--automation-read-root", "/work/assets", "--automation-write-root", "/work/save"]
        for flag, app, params in (
            ("--headless", "material", roots), ("--headless", "material", roots[:2]),
            ("--headless", "material", roots[:-1]), ("--headless", "material", [*roots, *roots]),
            ("--headless", "material", [*roots[:-1], "relative"]), ("--headless", "texture", roots),
            ("--when-closed", "material", roots),
        ):
            args = ["craft_mcp.py", app, "examples", "cli", "mcp", flag, *params]
            for value, failed in (
                (empty, False), (empty, True), ({"read_folder": None, "write_folder": None}, False),
                (dict(empty, read_folder="/from-editor"), False),
                (dict(empty, write_folder="/from-editor"), False),
            ):
                result = dict(structuredContent=dict(value), isError=failed,
                              content=[dict(type="text", text=json.dumps(value))])
                with self.subTest(args=args, failed=failed, value=value), patch.object(sys, "argv", list(args)):
                    returned_path(app, "agent_folders", {"result": result})
                    self.assertEqual(sys.argv, args)
                    actual = result["structuredContent"]
                    self.assertEqual(json.loads(result["content"][0]["text"]), actual)
                    if (flag, app, params, value, failed) == ("--headless", "material", roots, empty, False):
                        self.assertEqual(actual["read_folder"], "/work/assets")
                        self.assertEqual(actual["write_folder"], "/work/save")
                        self.assertNotIn("note", actual)
                    else:
                        self.assertEqual(actual, value)

    def test_unsupported_profiles(self):
        for path in ("materialcraft-cli", "outside/materialcraft-cli", str(self.editor), None):
            self.servers[MATERIAL]["command"] = path
            self.expect_paths({})
        self.servers[MATERIAL]["command"] = str(self.cli)
        self.servers[MATERIAL].pop("craft_session")
        self.expect_paths({})
        self.servers[MATERIAL]["craft_session"] = {"roots": True}
        self.servers[TEXTURE].pop("craft_session")
        self.expect_paths({})


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path, help="Trusted launcher and registered Linux profiles")
    folder = parser.parse_args().folder.resolve(strict=True)
    launcher = runpy.run_path(str(folder / "launch.py"))["arguments"]
    returned_path = runpy.run_path(str(folder / "session_paths.py"))["returned_path"]
    profiles = json.loads((folder / "profiles.json").read_bytes())
    unittest.main(argv=[__file__], verbosity=2)
