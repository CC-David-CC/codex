import unittest
import qcodex


class WorkerCatalog(unittest.TestCase):
    def test_nano(self):
        registry=qcodex.load_registry()
        for name in ("llm-60-gpu","chonk","nemochonk"):
            self.assertEqual(qcodex.resolve_model(name,registry),"nemochonk-llm-60-gpu")
        nano=next(m for m in qcodex.resolved_models(registry) if m["alias"]=="llm-60-gpu")
        self.assertEqual(set(nano["thinking"]["modes"]),{"low","high","xhigh"})
        with self.assertRaises(RuntimeError):
            qcodex.resolve_model("llm-60-cpu", registry)
        with self.assertRaises(RuntimeError):
            qcodex.resolve_model("qwen4-llm-60-gpu",registry)
        with self.assertRaises(RuntimeError):
            qcodex.resolve_policy(nano, dict(output_tokens=400001))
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
        self.assertEqual(len(catalog), 3)
        self.assertEqual({m["slug"] for m in catalog if "image" in m["input_modalities"]},
                         {"qwen4-llm-49-gpu", "qwen4-r730-gpu", "nemochonk-llm-60-gpu"})
        for model in catalog:
            self.assertRegex(model["slug"], r"^(qwen4-.+-(cpu|gpu)|nemochonk-llm-60-gpu)$")
            self.assertEqual(model["visibility"], "list")
        for speed in ("xslow", "slow", "fast", "xfast"):
            for selector in (speed, "qwen4-" + speed):
                with self.assertRaises(RuntimeError):
                    qcodex.resolve_model(selector, registry)

    def test_only_filter_explicit_maintenance(self):
        from unittest.mock import patch
        groups = qcodex.load_registry()["models"]
        records = [{"id": m["id"], "webos": dict(m["worker_group"], schema=1,
                    kind=m["worker_group"].get("kind", "worker_group"), maintenance=m["id"].endswith("r730-gpu"))} for m in groups]
        with patch.object(qcodex, "key_path") as file, patch.object(qcodex, "read_key_file", return_value="test"), \
                patch.object(qcodex, "http_json", return_value=(200, {"data": records})):
            file.return_value.exists.return_value = True
            self.assertEqual(len(qcodex.enabled_models(groups)), 2)
            with self.assertRaisesRegex(RuntimeError,"maintenance"):
                qcodex.enabled_models(groups, "qwen4-r730-gpu")
            del records[0]["webos"]
            self.assertIn(records[0]["id"], [m["id"] for m in qcodex.enabled_models(groups)])

    def test_mixed_fleet_and_compaction(self):
        groups = qcodex.load_registry()["models"]
        rows = [dict(id=m["id"], webos=dict(m["worker_group"], schema=1, maintenance=False,
                                             kind=m["worker_group"].get("kind", "worker_group")))
                for m in groups]
        rows.append(dict(id="qwen4-r730-cpu", webos=dict(rows[0]["webos"], processor="cpu",host="r730")))
        rows[0]["webos"]["native_context_tokens"] = 800000
        rows[2]["webos"]["context_tokens"] = 800000
        registry = qcodex.load_registry(rows)
        models = qcodex.resolved_models(registry)
        self.assertEqual([m["auto_compact_token_limit"] for m in models], [600000,320000,600000])
        self.assertEqual([m["context_window"] for m in qcodex.catalog_payload(models)["models"]],
                         [800000,400000,800000])
        self.assertTrue(all(m["max_output_tokens"] == 400000 for m in models))
        self.assertEqual(qcodex.resolve_policy(models[0],dict(context_window=200000))["auto_compact_token_limit"],160000)
        self.assertEqual(rows[0]["webos"]["context_tokens"],400000)
        for malformed in (True, 800000.0, 800001, 399999, "800000"):
            rows[0]["webos"]["native_context_tokens"] = malformed
            with self.assertRaises(RuntimeError):
                qcodex.load_registry(rows)
        with self.assertRaises(RuntimeError):
            qcodex.load_registry(rows[-1:])

    def test_reply_ceiling_is_visible_separately_from_context(self):
        import io
        from unittest.mock import patch
        listing = [dict(id="qwen4-llm-49-gpu", webos=dict(schema=1, kind="worker_group",
                   hardware="RTX 4090", host="llm-49", processor="gpu", maintenance=False, slots=1,
                   vision=True, native_context_tokens=800000, context_tokens=400000, max_output_tokens=400000))]
        registry = qcodex.load_registry(listing)
        with patch.object(qcodex, "load_settings", return_value={}), patch("sys.stdout", new_callable=io.StringIO) as out:
            qcodex.display_settings(registry,"qwen4-llm-49-gpu")
        self.assertIn("800,000",out.getvalue())
        self.assertIn("600,000",out.getvalue())
        self.assertIn("up to 400,000",out.getvalue())
        self.assertNotIn("unmeasured",out.getvalue())
