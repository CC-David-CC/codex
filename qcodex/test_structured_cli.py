import io
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import qcodex as q


class Test(unittest.TestCase):
    def test_formats(self):
        with tempfile.TemporaryDirectory() as d:
            file = Path(d) / "input"
            for fmt in ["--json-object", "--grammar-file", "--json-schema"]:
                grammar = fmt == "--grammar-file"
                file.write_text(
                    'root ::= "red"'
                    if grammar
                    else '{"type":"object","properties":{},"required":[],"additionalProperties":false}'
                )
                text = "red" if grammar else "{}"
                response = {
                    "choices": [{"message": {"content": text}, "finish_reason": "stop"}]
                }
                with (
                    patch.object(q, "get_key", return_value="fixture"),
                    patch.object(q, "discovery", return_value=None),
                    patch.object(q, "http_json", return_value=(200, response)) as http,
                    patch("sys.stdout", new_callable=io.StringIO) as out,
                ):
                    q.main(
                        ["structured", "-m", "chonk", "--max-cc", "3", fmt]
                        + ([] if fmt == "--json-object" else [str(file)])
                        + ["hello"]
                    )
                    body = http.call_args.args[2]
                    self.assertEqual(body["model"], "nemochonk-llm-60-gpu")
                    self.assertEqual(out.getvalue(), text)
                    self.assertEqual(body["webos_max_cc"], 3)
                    self.assertNotIn("max_tokens", body)
                    self.assertIn("grammar" if grammar else "response_format", body)

    def test_only_complete_single_answers_are_printed(self):
        valid = {"finish_reason": "stop", "message": {"content": '{"color":"red"}'}}
        incomplete = [
            {},
            {"choices": [valid, valid]},
            {"choices": [None]},
            {"choices": [dict(valid, finish_reason="length")]},
            {
                "choices": [
                    dict(valid, message={"content": None, "reasoning_content": "draft"})
                ]
            },
            {
                "choices": [
                    dict(valid, message={"content": "{}", "tool_calls": [{"id": "c1"}]})
                ]
            },
            {"choices": [dict(valid, message={"content": "{"})]},
            {"choices": [dict(valid, message={"content": "[]"})]},
        ]
        for result in incomplete:
            with (
                self.subTest(result=result),
                patch.object(q, "get_key", return_value="fixture"),
                patch.object(q, "discovery", return_value=None),
                patch.object(q, "http_json", return_value=(200, result)) as api,
                patch("sys.stdout", new_callable=io.StringIO) as output,
            ):
                with self.assertRaises((RuntimeError, ValueError)):
                    q.main(
                        [
                            "structured",
                            "-m",
                            "llm-49-gpu",
                            "--json-object",
                            "Pick a color",
                        ]
                    )
                self.assertEqual(output.getvalue(), "")
                api.assert_called_once()
