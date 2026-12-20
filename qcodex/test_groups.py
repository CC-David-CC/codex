import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
import qcodex


class WorkerCatalog(unittest.TestCase):
    def test_nano(self):
        registry=qcodex.load_registry()
        for name in ("llm-60-gpu","chonk","nemochonk"):
            self.assertEqual(qcodex.resolve_model(name,registry),"nemochonk-llm-60-gpu")
        nano=next(m for m in qcodex.resolved_models(registry) if m["alias"]=="llm-60-gpu")
        self.assertEqual(set(nano["thinking"]["modes"]),{"low","high","xhigh"})
        self.assertEqual(qcodex.resolve_model("llm-60-cpu",registry),"qwen4-llm-60-cpu")
        with self.assertRaises(RuntimeError):
            qcodex.resolve_model("qwen4-llm-60-gpu",registry)
        cpu=next(m for m in qcodex.resolved_models(registry) if m["alias"]=="llm-60-cpu")
        self.assertEqual(cpu["input_modalities"],["text"])
        self.assertFalse(cpu["worker_group"].get("source"))
        self.assertEqual(list(cpu["thinking"]["modes"]),["none"])
        self.assertEqual(qcodex.resolve_policy(cpu,dict(output_tokens=99000))["output_tokens"],99000)
        with self.assertRaises(RuntimeError):
            qcodex.resolve_policy(cpu,dict(output_tokens=400001))
        self.assertEqual(nano["context_window"], 400000)
        self.assertEqual(nano["max_context_window"], 400000)
        self.assertEqual(nano["auto_compact_token_limit"], 320000)
        self.assertEqual(nano["input_modalities"],["text","image"])
        self.assertEqual(nano["max_output_tokens"], 400000)
        self.assertIn("400000", nano["context_status"])

    def test_nemo_context_tracks_live_listing(self):
        model_id = "nemochonk-llm-60-gpu"
        for capacity, output in ((400000,400000), (400000, 32768), (65536, 8192)):
            info = dict(schema=1, kind="nemochonk", hardware="RTX PRO 6000", vision=False,
                        maintenance=False, host="llm-60", processor="gpu", slots=1,
                        context_tokens=capacity, max_output_tokens=output)
            registry = qcodex.load_registry([dict(id=model_id, webos=info)])
            model, = qcodex.resolved_models(registry)
            self.assertEqual(model["context_window"], capacity)
            self.assertEqual(model["max_context_window"], capacity)
            self.assertEqual(model["auto_compact_token_limit"], capacity * 8 // 10)
            self.assertEqual(model["max_output_tokens"], output)
            self.assertIn(str(capacity), model["context_status"])

    def test_live_probe_leaves_room_for_nemo_reasoning(self):
        from unittest.mock import patch
        answer = {"output": [{"type": "message", "content": [
            {"type": "output_text", "text": "connected"}]}]}
        with patch.object(qcodex, "get_key", return_value="synthetic"), \
             patch.object(qcodex, "http_json", return_value=(200, answer)) as send:
            qcodex.live_probe("nemochonk-llm-60-gpu", 15)
            self.assertEqual(send.call_args.args[2]["max_output_tokens"], 512)
            self.assertEqual(send.call_args.args[2]["reasoning"], {"effort": "low"})
            qcodex.live_probe("qwen4-llm-49-gpu", 15)
            self.assertEqual(send.call_args.args[2]["max_output_tokens"], 32)
            self.assertNotIn("reasoning", send.call_args.args[2])

    def test_only_named_processors(self):
        registry = qcodex.load_registry()
        catalog = qcodex.catalog_payload(qcodex.resolved_models(registry))["models"]
        self.assertEqual(len(catalog), 6)
        self.assertEqual({m["slug"] for m in catalog if "image" in m["input_modalities"]},
                         {"qwen4-llm-49-gpu", "qwen4-llm-49-cpu", "qwen4-r730-gpu", "qwen4-r730-cpu", "nemochonk-llm-60-gpu"})
        for model in catalog:
            self.assertRegex(model["slug"], r"^(qwen4-.+-(cpu|gpu)|nemochonk-llm-60-gpu)$")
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
