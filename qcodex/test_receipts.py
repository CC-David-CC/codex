from unittest import TestCase
from unittest.mock import patch
from uuid import uuid4

import qcodex


class Receipts(TestCase):
    def setUp(self):
        self.row = dict(scope="turn", thread=str(uuid4()), turn=str(uuid4()), pending=0, requests=1,
                        workers=["qwen4-llm-49-cpu"], elapsed_ms=3963, cc=21, resident=8381, host_ram=0,
                        local_disk=0, evaluated=12, accepted=23)

    def test_side_followup(self):
        self.assertEqual(qcodex.turn_summary(self.row),
                         "llm-49 CPU · 3.96s · 21 CC · 99.86% cache reuse\n"
                         "Input 8,393 · resident 8,381 · RAM 0 · disk 0\nNewly evaluated 12 · generated 23")

    def test_nano_fork_receipt(self):
        row = dict(self.row, workers=["nemochonk-new-box-gpu"], resident=23, evaluated=8, accepted=2, cc=32)
        value = qcodex.turn_summary(row)
        self.assertIn("32 CC · 74.19% cache reuse", value)
        self.assertIn("Input 31 · resident 23", value)
        self.assertIn("Newly evaluated 8 · generated 2", value)

    def test_mixed(self):
        value = qcodex.turn_summary(dict(self.row, resident=10, host_ram=5, local_disk=2, evaluated=3))
        self.assertIn("85.00%", value)
        self.assertIn("Input 20", value)
        self.assertIn("n/a", qcodex.turn_summary(dict(self.row, resident=0, evaluated=0)))

    def test_pending_then_settled(self):
        pending = dict(self.row, pending=1, elapsed_ms=None)
        self.assertNotIn("CC", qcodex.turn_summary(pending))
        with patch.object(qcodex, "get_key", return_value="fixture"), patch.object(qcodex.time, "sleep"), \
                patch.object(qcodex, "http_json", side_effect=[(404, {}), (200,pending), (200,self.row)]):
            self.assertEqual(qcodex.turn_usage(self.row["thread"], self.row["turn"], True), self.row)

    def test_wrong_identity(self):
        with patch.object(qcodex, "get_key", return_value="fixture"), \
                patch.object(qcodex, "http_json", return_value=(200, self.row)), self.assertRaises(RuntimeError):
            qcodex.turn_usage(uuid4(), self.row["turn"], False)

    def test_assessments_reported_without_double_counting(self):
        row = dict(self.row, assessments=1, assessed_cc=87, waivers=1, cc=0,
                   unknown=1111, assessment_reviews=1)
        summary = qcodex.turn_summary(row)
        self.assertIn("0 CC", summary)
        self.assertIn("waived 1", summary)
        self.assertIn("unknown tokens 1,111", summary)
        self.assertNotIn("87 CC", summary)
        self.assertIn("Incomplete assessment", qcodex.turn_summary(dict(row, unknown=False)))
        with self.assertRaises(ValueError):
            qcodex.usage_assessment(dict(row, waivers=2))

    def test_goal_summary_and_identity(self):
        goal = str(uuid4())
        row = dict(self.row, goal=goal, assessments=1, assessed_cc=43, waivers=1,
                   requests=3, unknown=9, assessment_reviews=0)
        with patch.object(qcodex, "get_key", return_value="fixture"), \
                patch.object(qcodex, "http_json", return_value=(200, row)), patch("builtins.print") as output:
            self.assertEqual(qcodex.main(["goal-usage", "--goal", goal, "--summary"]), 0)
            text = output.call_args.args[0]
            self.assertIn("21 CC settled", text)
            self.assertIn("waived 1", text)
            self.assertNotIn("43 CC", text)
            with self.assertRaisesRegex(RuntimeError, "identity"):
                qcodex.main(["goal-usage", "--goal", str(uuid4())])
            output.assert_called_once()
