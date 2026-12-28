"""Use an offline WebOS catalog and an exact, recorded transport for each case."""
import io
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

import qcodex as q


ROOT = Path(__file__).resolve().parent
EXAMPLES = ROOT / "examples/continue-reply"
MODEL = "qwen4-llm-49-gpu"
BASE = ["continue-reply", "-m", MODEL]
SIMPLE = ["--stdin", "--prompt", "Count to three."]
PREFIX = b"One, two, "


def worker():
    return {
        "id": MODEL,
        "webos": {
            "schema": 1, "kind": "worker_group", "host": "llm-49", "processor": "gpu",
            "hardware": "test", "vision": False, "maintenance": False, "slots": 1,
            "max_output_tokens": 1000, "context_tokens": 10000, "continue_final_message": True,
        },
    }


def reply(suffix="three.", reason="stop"):
    return {"choices": [{"message": {"role": "assistant", "content": suffix}, "finish_reason": reason}],
            "usage": {"prompt_tokens": 50, "completion_tokens": 7}}


class Command(unittest.TestCase):
    def setUp(self):
        self.listing = [worker()]
        self.key = self.patch("get_key", return_value="fixture")
        self.catalog = self.patch("discovery", return_value=self.listing)
        self.http = self.patch("http_json", return_value=(200, reply()))

    def patch(self, attr, **kwargs):
        cm = patch.object(q, attr, **kwargs)
        self.addCleanup(cm.stop)
        return cm.start()

    def run_cli(self, args, source=PREFIX, model=MODEL):
        sin = io.TextIOWrapper(io.BytesIO(source), encoding="utf-8")
        sout = io.TextIOWrapper(io.BytesIO(), encoding="utf-8")
        self.err = io.StringIO()
        with patch.object(sys, "stdin", sin), patch.object(sys, "stdout", sout), patch.object(sys, "stderr", self.err):
            status = q.main(["continue-reply", "-m", model, *args])
            sout.flush()
            data = sout.buffer.getvalue()
        return status, data

    def receipt_fixture(self, model=MODEL, **changes):
        self.listing[0] = worker()
        kind = "nemochonk" if model.startswith("nemochonk-") else "worker_group"
        self.listing[0]["webos"].update(turn_usage=True, kind=kind, host=model.split("-", 1)[1][:-4])
        self.listing[0]["id"] = model
        def transport(url, key, *args, **kwargs):
            if url == q.BASE + "/chat/completions":
                self.sent = kwargs["extra_headers"]
                return 200, reply()
            thread = self.sent["X-WebOS-QCodex-Thread"]
            turn = self.sent["X-WebOS-QCodex-Turn"]
            self.assertNotEqual(thread, turn)
            self.assertFalse(args, "receipt lookup must be GET")
            self.assertEqual(url, f"{q.BASE}/goal-usage?scope=turn&thread={thread}&turn={turn}")
            row = dict(scope="turn", thread=thread, turn=turn, workers=[model], pending=0,
                       requests=1, completed=1, cc=31, resident=24, host_ram=1, local_disk=0,
                       evaluated=25, accepted=7, elapsed_ms=1270)
            return 200, {**row, **changes}
        self.http.side_effect = transport

    def test_receipt_on_stderr_keeps_suffix_exact(self):
        self.receipt_fixture()
        self.assertEqual(self.run_cli([*SIMPLE, "--receipt", "--suffix-only"]), (0, b"three."))
        self.assertIn("31 CC · 50.00% cache reuse", self.err.getvalue())
        self.assertIn("Newly evaluated 25 · generated 7", self.err.getvalue())
        self.assertEqual(self.http.call_count, 2)

    def test_receipt_on_nemo_and_qwen(self):
        for model in ("nemochonk-llm-60-gpu", MODEL, "qwen4-r730-gpu"):
            with self.subTest(model=model):
                self.receipt_fixture(model)
                status, out = self.run_cli([*SIMPLE, "--json", "--receipt"], model=model)
                self.assertEqual(status, 0)
                row = json.loads(out)
                self.assertEqual(row["model"], model)
                self.assertEqual(row["turn"], self.sent["X-WebOS-QCodex-Turn"])
                self.assertEqual(row["thread"], self.sent["X-WebOS-QCodex-Thread"])
                self.assertEqual(row["receipt"]["cc"], 31)
                self.assertEqual(row["receipt"]["workers"], [model])
                self.assertEqual(row["usage"], reply()["usage"])
                self.assertEqual(self.err.getvalue(), "")

    def test_unsettled_or_wrong_receipt_never_becomes_a_charge(self):
        for more in (dict(thread="wrong"), dict(workers=["other"]), dict(requests=2),
                     dict(cc=-1), dict(cc=True), dict(completed=0), dict(pending=1)):
            with self.subTest(more=more), patch.object(q.time, "sleep"):
                self.http.reset_mock()
                self.receipt_fixture(**more)
                status, out = self.run_cli([*SIMPLE, "--receipt", "--json"])
                self.assertEqual(status, 0)
                self.assertNotIn("cc", json.loads(out)["receipt"] or {})
                self.assertEqual(json.loads(out)["suffix"], "three.")
                self.assertIn("qcodex turn-usage --thread ", self.err.getvalue())
                self.assertEqual(sum(len(c.args) == 3 for c in self.http.call_args_list), 1)

    def test_assessment_keeps_actual_cc_separate(self):
        extra = dict(assessments=1, assessed_cc=71, waivers=1, unknown=3, assessment_reviews=0)
        self.receipt_fixture(cc=0, **extra)
        status, out = self.run_cli([*SIMPLE, "--json", "--receipt"])
        self.assertEqual(status, 0)
        receipt = json.loads(out)["receipt"]
        self.assertEqual(receipt["cc"], 0)
        self.assertEqual({k: receipt[k] for k in extra}, extra)

    def test_unusable_assessment_preserves_continuation(self):
        self.receipt_fixture(assessments=1)
        status, out = self.run_cli([*SIMPLE, "--json", "--receipt"])
        row = json.loads(out)
        self.assertEqual((status, row["suffix"], row["receipt"]), (0, "three.", None))
        self.assertIn("receipt unavailable", self.err.getvalue())

    def test_receipt_network_failure_keeps_answer_and_lookup(self):
        self.receipt_fixture()
        self.http.side_effect = [(200, reply()), TimeoutError("fixture")]
        self.assertEqual(self.run_cli([*SIMPLE, "--receipt"]), (0, PREFIX + b"three."))
        self.assertIn("receipt unavailable", self.err.getvalue())
        self.assertEqual(self.http.call_count, 2)

    def test_no_receipt_support_fails_before_generation(self):
        with self.assertRaisesRegex(RuntimeError, "receipts"):
            self.run_cli([*SIMPLE, "--receipt"])
        self.http.assert_not_called()

    def test_unknown_post_prints_receipt_lookup_and_no_retry(self):
        self.receipt_fixture()
        self.http.side_effect = TimeoutError("fixture")
        with self.assertRaisesRegex(RuntimeError, "qcodex turn-usage --thread"):
            self.run_cli([*SIMPLE, "--receipt"])
        self.assertEqual(self.http.call_count, 1)

    def test_single_request_and_join(self):
        self.assertEqual(self.run_cli([*SIMPLE, "--max-cc", "2500", "--output-tokens", "24"]),
                         (0, PREFIX + b"three."))
        self.assertEqual(self.http.call_count, 1)
        url, key, data = self.http.call_args.args
        self.assertEqual((url, key), (q.BASE + "/chat/completions", "fixture"))
        self.assertEqual(data, {"model": MODEL, "messages": [
            {"role": "user", "content": "Count to three."},
            {"role": "assistant", "content": "One, two, "}],
            "continue_final_message": True, "add_generation_prompt": False,
            "stream": False, "max_tokens": 24, "webos_max_cc": 2500})
        self.assertRegex(self.http.call_args.kwargs["extra_headers"]["Idempotency-Key"],
                         r"^continue-reply-[0-9a-f]{32}$")

    def test_suffix_does_not_echo_prefix(self):
        self.assertEqual(self.run_cli([*SIMPLE, "--suffix-only"]), (0, b"three."))

    def test_do_not_strip_intentional_repetition(self):
        self.http.return_value = 200, reply("very good")
        self.assertEqual(self.run_cli(SIMPLE, b"very "), (0, b"very very good"))

    def test_file_exact_utf8_crlf_no_mutation(self):
        raw = "\tλ = 3\r\n    ".encode("utf-8")
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "notes"
            path.write_bytes(raw)
            result = self.run_cli(["--prefix-file", str(path), "--prompt", "Explain."])
            self.assertEqual(result, (0, raw + b"three."))
            self.assertEqual(path.read_bytes(), raw)

    def test_example_history_content_and_accounting(self):
        path = EXAMPLES / "history.json"
        before = path.read_bytes()
        self.http.return_value = 200, reply("Deimos.")
        status, out = self.run_cli(["--messages", str(path), "--json"])
        self.assertEqual(status, 0)
        self.assertEqual(path.read_bytes(), before)
        self.assertEqual(self.http.call_args.args[2]["messages"], json.loads(before))
        self.assertEqual(json.loads(out), {"model": MODEL, "prefix": "The two moons are Phobos and ",
                         "suffix": "Deimos.", "finish_reason": "stop", "usage": reply()["usage"]})

    def test_dry_run_no_account_or_network(self):
        args = ["--prefix-file", str(EXAMPLES / "prefix.txt"), "--prompt", "Check a filter.", "--dry-run"]
        status, out = self.run_cli(args)
        self.assertEqual(status, 0)
        self.assertTrue(json.loads(out)["messages"][-1]["content"].endswith("input.\n"))
        for fn in (self.key, self.catalog, self.http):
            fn.assert_not_called()

    def test_real_launcher_no_key_for_preview(self):
        with tempfile.TemporaryDirectory() as tmp:
            result = subprocess.run([sys.executable, "-B", str(ROOT / "qcodex.py"), *BASE, *SIMPLE,
                                     "--output-tokens", "24", "--dry-run"], env={"HOME": tmp, "LANG": "C.UTF-8"},
                                    input=PREFIX, capture_output=True, check=True, timeout=10)
            data = json.loads(result.stdout)
            self.assertEqual(data["messages"][-1], {"role": "assistant", "content": "One, two, "})
            self.assertEqual(data["max_tokens"], 24)
            self.assertEqual(list(Path(tmp).iterdir()), [])

    def test_refuse_missing_capability_false_and_invalid(self):
        for flag in (False, 1, "true", None):
            self.listing[0]["webos"]["continue_final_message"] = flag
            with self.subTest(flag=flag), self.assertRaises(RuntimeError):
                self.run_cli(SIMPLE)
        del self.listing[0]["webos"]["continue_final_message"]
        with self.assertRaises(RuntimeError):
            self.run_cli(SIMPLE)
        self.http.assert_not_called()

    def test_maintenance_and_limits(self):
        with self.assertRaises(RuntimeError):
            self.run_cli([*SIMPLE, "--output-tokens", "1001"])
        self.listing[0]["webos"]["maintenance"] = True
        with self.assertRaises(RuntimeError):
            self.run_cli(SIMPLE)
        self.http.assert_not_called()

    def test_invalid_input_never_asks_for_key(self):
        for args in ([], ["--stdin"], ["--prompt", "X"], [*SIMPLE, "--prefix-file", "file"],
                     [*SIMPLE, "--output-tokens", "0"], [*SIMPLE, "--max-cc", "2400001"],
                     [*SIMPLE, "--json", "--suffix-only"], [*SIMPLE, "--tools"]):
            with self.subTest(args=args), self.assertRaises(SystemExit):
                self.run_cli(args)
        for raw in (b"", b"\xff", b"\0"):
            with self.subTest(raw=raw), self.assertRaises(ValueError):
                self.run_cli(SIMPLE, raw)
        self.key.assert_not_called()
        self.http.assert_not_called()

    def test_wrong_role_and_tools_refused_in_history(self):
        user = {"role": "user", "content": "Q"}
        assistant = {"role": "assistant", "content": "A"}
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "input"
            for rows in ([], [user], [assistant], [user, user, assistant], [user, dict(assistant, tool_calls=[])],
                         [user, dict(assistant, reasoning_content="X")], [user, dict(assistant, content=None)]):
                path.write_text(json.dumps(rows))
                with self.subTest(rows=rows), self.assertRaises(ValueError):
                    self.run_cli(["--messages", str(path)])
        self.key.assert_not_called()
        self.http.assert_not_called()

    def test_length_returns_partial_and_distinct_status(self):
        self.http.return_value = 200, reply("thr", "length")
        self.assertEqual(self.run_cli(SIMPLE), (3, PREFIX + b"thr"))
        self.assertIn("still partial", self.err.getvalue())
        self.assertEqual(self.http.call_count, 1)

    def test_empty_stop_is_a_valid_suffix(self):
        self.http.return_value = 200, reply("")
        self.assertEqual(self.run_cli(SIMPLE), (0, PREFIX))

    def test_no_automatic_retry_on_uncertain_charge(self):
        self.http.side_effect = TimeoutError("fixture")
        with self.assertRaisesRegex(RuntimeError, "No retry"):
            self.run_cli(SIMPLE)
        self.assertEqual(self.http.call_count, 1)

    def test_no_retry_on_rejection(self):
        self.http.return_value = 402, {}
        with self.assertRaisesRegex(RuntimeError, "402"):
            self.run_cli(SIMPLE)
        self.assertEqual(self.http.call_count, 1)

    def test_bad_response_fails_closed(self):
        tool = reply()
        tool["choices"][0]["message"]["tool_calls"] = [{"name": "unexpected"}]
        for response in ({}, {"choices": []}, reply(None), reply("ok", "tool_calls"), tool):
            self.http.return_value = 200, response
            with self.subTest(response=response), self.assertRaises(RuntimeError):
                self.run_cli(SIMPLE)
        self.assertEqual(self.http.call_count, 5)


if __name__ == "__main__":
    unittest.main()
