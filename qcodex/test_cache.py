from unittest import TestCase
from unittest.mock import patch
from uuid import uuid4
import qcodex


class CacheCommands(TestCase):
    def setUp(self):
        self.row = dict(thread=str(uuid4()), action="preview", copies=[
            dict(kind="automatic", bytes=10000000, worker="qwen4-llm-49-gpu", cold_input_cc=720)],
            confirm="aa12345678bb", unavailable=[], unsupported=[], busy=False)

    def test_preview_and_confirmation(self):
        code, prompt = qcodex.cache_summary(self.row, tui=True).splitlines()
        self.assertEqual(code, self.row["confirm"])
        self.assertIn("720 CC", prompt)
        self.assertIn("named tips", prompt)
        self.assertNotIn(code, prompt)
        self.assertIn("Chat saved only", qcodex.cache_summary(self.row, tip=True))
        self.row["copies"][0]["kind"] = "named"
        self.assertIn("Saved to disk", qcodex.cache_summary(self.row, tip=True))

    def test_different_thread_and_expiration(self):
        with patch.object(qcodex, "get_key", return_value="fixture"), patch.object(
            qcodex, "http_json", side_effect=[(200, self.row), (409,{})]
        ):
            with self.assertRaises(RuntimeError):
                qcodex.chat_cache(uuid4(), "preview")
            with self.assertRaisesRegex(RuntimeError, "expired"):
                qcodex.chat_cache(self.row["thread"], "clear", self.row["confirm"])

    def test_clear_only_previews(self):
        with patch.object(qcodex,"chat_cache", return_value=self.row) as api, patch("builtins.print"):
            qcodex.main(["cache", "--thread", self.row["thread"], "--summary", "clear", "--tui"])
            self.assertEqual(api.call_args.args[1:], ("preview", ""))

    def test_ram_profiles_are_distinct_and_unreachable_readers_are_unknown(self):
        ram = dict(worker="qwen4-llm-49-cpu", parent=8537, btw=0, branch=1002, checked=1, total=1)
        row = dict(self.row, action="status", cpu_ram=ram)
        del row["confirm"]
        text = qcodex.cache_summary(row)
        self.assertIn("parent 8,537 tokens", text)
        self.assertIn("/btw cold", text)
        self.assertIn("qtree branch 1,002 tokens", text)
        ram.update(total=4, btw=790, branch=0)
        text = qcodex.cache_summary(row)
        self.assertIn("/btw 790 tokens", text)
        self.assertIn("qtree branch unknown", text)
        self.assertIn("1 of 4", text)
        self.assertNotIn("cold", text)

    def test_gateway_restart_only_retries_a_read(self):
        t, v = uuid4(), uuid4()
        receipt = dict(scope="turn", thread=str(t), turn=str(v), pending=0)
        with patch.object(qcodex, "get_key", return_value="fixture"), patch.object(
                qcodex.time, "sleep"), patch.object(qcodex, "http_json", side_effect=[
                    (502,{}), (503,{}), (504,{}), (200,receipt)]) as get:
            self.assertEqual(qcodex.turn_usage(t, v, True), receipt)
            self.assertEqual(get.call_count, 4)
            self.assertTrue(all("/goal-usage?" in c.args[0] and len(c.args)==2 for c in get.call_args_list))


class PreparationCommands(TestCase):
    def setUp(self):
        self.thread, self.turn = uuid4(), uuid4()
        self.quote = dict(model="qwen4-test-cpu", quote="x", action="quote-cpu", hold_cc=3300,
                          ram_cc=550, disk_cc=855, saved_tokens=8200, new_tokens=790,
                          turn=str(self.turn), thread=str(self.thread))

    def test_free_quote_and_cap(self):
        with patch.object(qcodex, "chat_cache", side_effect=lambda *_: dict(self.quote)), patch.object(
                qcodex, "http_json") as post:
            quote = qcodex.cpu_preparation(self.thread, None, None)
            self.assertIn("3,300 CC", qcodex.preparation_summary(quote))
            self.assertNotIn("quote", quote)
            with self.assertRaises(RuntimeError):
                qcodex.cpu_preparation(self.thread, self.turn, 3299)
            with self.assertRaises(RuntimeError):
                qcodex.cpu_preparation(self.thread, uuid4(), 3300)
            post.assert_not_called()

    def test_preparation_binds_parent_and_verifies_receipt(self):
        usage = dict(requests=1, pending=0, workers=[self.quote['model']], accepted=0,
                     evaluated=790, host_ram=0, local_disk=8200, cc=855)
        with patch.object(qcodex, "chat_cache", side_effect=lambda *_: dict(self.quote)), patch.object(
                qcodex, "http_json", return_value=(200, {"usage":dict(prompt_tokens=8990, completion_tokens=0)})
                ) as post, patch.object(qcodex, "get_key", return_value="test"), patch.object(
                qcodex, "turn_usage", return_value=usage):
            result = qcodex.cpu_preparation(self.thread, self.turn, 3300)
            self.assertEqual(result["charged_cc"], 855)
            headers = post.call_args.kwargs["extra_headers"]
            self.assertEqual(headers["X-WebOS-QCodex-Fork-Parent"], str(self.thread))
            self.assertNotEqual(headers["X-WebOS-QCodex-Thread"], str(self.thread))
            self.assertEqual(post.call_args.args[2]["qcodex_prepare"]["max_cc"], 3300)
            usage["accepted"] = 1
            with self.assertRaises(RuntimeError):
                qcodex.cpu_preparation(self.thread, self.turn, 3300)
            post.return_value = (409, {"error":{"code":"already_prepared"}})
            self.assertEqual(qcodex.cpu_preparation(self.thread, self.turn, 3300)["charged_cc"], 0)

    def test_receipt_resolves_a_stalled_response_without_resubmitting(self):
        from threading import Event

        release = Event()
        def stalled(*args, **kwargs):
            release.wait(3)
            return 504, {}

        receipt = dict(requests=1, completed=1, pending=0, workers=[self.quote["model"]],
                       accepted=0, evaluated=790, host_ram=0, local_disk=8200, cc=855)
        try:
            with patch.object(qcodex, "PREPARATION_POLL_SECONDS", 0.01), patch.object(
                    qcodex, "get_key", return_value="fixture"), patch.object(
                    qcodex, "chat_cache", return_value=dict(self.quote)), patch.object(
                    qcodex, "http_json", side_effect=stalled) as post, patch.object(
                    qcodex, "turn_usage", side_effect=[{"pending":1}, receipt]) as lookup:
                result = qcodex.cpu_preparation(self.thread, self.turn, 3300)
                self.assertEqual(result["charged_cc"], 855)
                self.assertEqual(lookup.call_count, 2)
                post.assert_called_once()
                headers = post.call_args.kwargs["extra_headers"]
                for poll in lookup.call_args_list:
                    child, turn, _ = poll.args
                    self.assertEqual(headers["X-WebOS-QCodex-Thread"], str(child))
                    self.assertEqual(headers["X-WebOS-QCodex-Turn"], str(turn))
        finally:
            release.set()

    def test_disconnected_needs_completed_and_matching_receipt(self):
        receipt = dict(requests=1, completed=0, pending=0, workers=[self.quote["model"]],
                       accepted=0, evaluated=790, host_ram=0, local_disk=8200, cc=855)
        with patch.object(qcodex, "get_key", return_value="fixture"), patch.object(
                qcodex, "chat_cache", side_effect=lambda *_: dict(self.quote)), patch.object(
                qcodex, "http_json", side_effect=ConnectionResetError) as post, patch.object(
                qcodex, "turn_usage", return_value=receipt):
            with self.assertRaisesRegex(RuntimeError, "unconfirmed"):
                qcodex.cpu_preparation(self.thread, self.turn, 3300)
            receipt.update(completed=1, evaluated=789)
            with self.assertRaisesRegex(RuntimeError, "Unverified"):
                qcodex.cpu_preparation(self.thread, self.turn, 3300)
            receipt["evaluated"] = 790
            self.assertEqual(qcodex.cpu_preparation(self.thread, self.turn, 3300)["charged_cc"], 855)
            self.assertEqual(post.call_count, 3)
