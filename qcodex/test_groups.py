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
