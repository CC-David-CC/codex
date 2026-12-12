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
