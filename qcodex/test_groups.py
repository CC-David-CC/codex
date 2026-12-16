import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
import qcodex


class WorkerCatalog(unittest.TestCase):
    def test_only_named_processors(self):
        registry = qcodex.load_registry()
        catalog = qcodex.catalog_payload(qcodex.resolved_models(registry))["models"]
        self.assertEqual(len(catalog), 6)
        self.assertEqual({m["slug"] for m in catalog if "image" in m["input_modalities"]},
                         {"qwen4-" + host + "-gpu" for host in ("llm-49","llm-60")})
        for model in catalog:
            self.assertRegex(model["slug"], r"^qwen4-.+-(cpu|gpu)$")
            self.assertEqual(model["visibility"], "list")
        for speed in ("xslow", "slow", "fast", "xfast"):
            for selector in (speed, "qwen4-" + speed):
                with self.assertRaises(RuntimeError):
                    qcodex.resolve_model(selector, registry)

    def test_reject_retired_saved_settings_without_substitution(self):
        registry = qcodex.load_registry()
        with TemporaryDirectory() as directory, patch.object(qcodex, "config_dir", return_value=Path(directory)):
            path = Path(directory) / "webos-settings.json"
            for discovered in (False, True):
                for speed in ("xslow", "slow", "fast", "xfast"):
                    retired = "qwen4-" + speed
                    for field in ("default_model", "model_settings", "reasoning_settings"):
                        with self.subTest(discovered=discovered, speed=speed, field=field):
                            saved = qcodex.defaults(registry)
                            saved[field] = retired if field == "default_model" else {retired: {}}
                            path.write_text(json.dumps(saved))
                            with self.assertRaises(RuntimeError):
                                qcodex.load_settings(dict(registry, discovered=discovered))
                            self.assertEqual(json.loads(path.read_text()), saved)

    def test_valid_saved_processor_and_missing_settings(self):
        registry = qcodex.load_registry()
        with TemporaryDirectory() as directory, patch.object(qcodex, "config_dir", return_value=Path(directory)):
            path = Path(directory) / "webos-settings.json"
            self.assertEqual(qcodex.load_settings(registry), qcodex.defaults(registry))
            model = registry["models"][-1]["id"]
            saved = dict(schema=1, default_model=model, model_settings={model: {}}, reasoning_settings={model: {}})
            path.write_text(json.dumps(saved))
            self.assertEqual(qcodex.load_settings(registry), saved)
            saved["default_model"] = "qwen4-unavailable-cpu"
            path.write_text(json.dumps(saved))
            self.assertEqual(qcodex.load_settings(dict(registry, discovered=True)), saved)

    def test_only_filter_explicit_maintenance(self):
        groups = qcodex.load_registry()["models"]
        records = [{"id": m["id"], "webos": {"maintenance": m["id"].endswith("-cpu")}} for m in groups]
        with patch.object(qcodex, "key_path") as file, patch.object(qcodex, "read_key_file", return_value="test"), \
                patch.object(qcodex, "http_json", return_value=(200, {"data": records})):
            file.return_value.exists.return_value = True
            self.assertEqual(len(qcodex.enabled_models(groups)), 3)
            with self.assertRaisesRegex(RuntimeError,"maintenance"):
                qcodex.enabled_models(groups, "qwen4-llm-49-cpu")
            del records[0]["webos"]
            self.assertIn(records[0]["id"], [m["id"] for m in qcodex.enabled_models(groups)])
