"""Motor trial labels belong to the exact successful call."""

import json
import unittest
from unittest.mock import Mock

import solid_compact as adapter


class MotorSummary(unittest.TestCase):
    def setUp(self):
        self.value = {
            "axes": [{}],
            "supply": {"returned_j": 1.839e-5},
            "feasible": True,
        }

    def run_trial(self, result, accepts, command="motion.motor_check"):
        invoke = Mock(return_value=result)
        args = {
            "command": command,
            "params": {"supply": {"accepts_regeneration": accepts}},
        }
        response = adapter.dispatch(invoke, "execute", args)
        invoke.assert_called_once_with("execute", **args)
        return response

    def test_warning_count_comes_from_this_trial(self):
        for accepts, warnings in (
            (True, None),
            (False, []),
            (True, ["Start angle"]),
            (False, ["Start angle", "Supply"]),
            (False, ["Supply", "Supply"]),
        ):
            with self.subTest(accepts=accepts, warnings=warnings):
                data = dict(self.value)
                if warnings is not None:
                    data["warnings"] = warnings
                reply = adapter.message(data)
                raw = reply["content"][0]["text"]
                result = self.run_trial(reply, accepts)
                text = result["content"][0]["text"]
                self.assertFalse(result["isError"])
                self.assertEqual(reply["content"][0]["text"], raw)
                self.assertTrue(text.endswith(raw[1:]))
                self.assertEqual(
                    json.loads(text),
                    {
                        **data,
                        "supply_accepts_regeneration": accepts,
                        "warning_count": len(warnings or []),
                    },
                )

    def test_no_guessing_and_no_edit_replays(self):
        for response in (
            adapter.message(self.value, error=True),
            adapter.message({**self.value, "warning_count": 77}),
            adapter.message({**self.value, "warnings": None}),
            adapter.message({**self.value, "supply_accepts_regeneration": False}),
            adapter.message("Description only"),
            {"content": [{"type": "text", "text": "{"}]},
            {"content": []},
            {"content": [{"type": "image", "text": json.dumps(self.value)}]},
        ):
            self.assertIs(self.run_trial(response, True), response)
        response = adapter.message(self.value)
        for option in (None, "yes", 1):
            self.assertIs(self.run_trial(response, option), response)
        self.assertIs(self.run_trial(response, True, "joint.edit"), response)
