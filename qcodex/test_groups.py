import unittest
import qcodex


class WorkerCatalog(unittest.TestCase):
    def test_only_named_processors(self):
        registry = qcodex.load_registry()
        catalog = qcodex.catalog_payload(qcodex.resolved_models(registry))["models"]
        self.assertEqual(len(catalog), 9)
        self.assertEqual({m["slug"] for m in catalog if "image" in m["input_modalities"]},
                         {"qwen4-" + host + "-gpu" for host in ("llm-49","llm-60","llm-79","monitor-middle")})
        for model in catalog:
            self.assertRegex(model["slug"], r"^qwen4-.+-(cpu|gpu)$")
            self.assertEqual(model["visibility"], "list")
        for speed in ("xslow", "slow", "fast", "xfast"):
            for selector in (speed, "qwen4-" + speed):
                with self.assertRaises(RuntimeError):
                    qcodex.resolve_model(selector, registry)

    def test_only_filter_explicit_maintenance(self):
        from unittest.mock import patch
        groups = qcodex.load_registry()["models"]
        records = [{"id": m["id"], "webos": {"maintenance": m["id"].endswith("-cpu")}} for m in groups]
        with patch.object(qcodex, "key_path") as file, patch.object(qcodex, "read_key_file", return_value="test"), \
                patch.object(qcodex, "http_json", return_value=(200, {"data": records})):
            file.return_value.exists.return_value = True
            self.assertEqual(len(qcodex.enabled_models(groups)), 5)
            with self.assertRaisesRegex(RuntimeError,"maintenance"):
                qcodex.enabled_models(groups, "qwen4-llm-49-cpu")
            del records[0]["webos"]
            self.assertIn(records[0]["id"], [m["id"] for m in qcodex.enabled_models(groups)])
