import unittest
from unittest.mock import patch
from uuid import uuid4
import fleet_ui as ui


class TeamAdapter(unittest.TestCase):
    def test_team_routes_and_original_cancellation(self):
        data = dict(thread=str(uuid4()), model="qwen4-test-gpu")
        for op in ("projects", "project", "team", "fanout", "team-watch", "result", "cancel"):
            with patch.object(ui, "controller", return_value={"ok": 1}):
                self.assertEqual(ui.dispatch(dict(data, action={"op": op})), {"ok": 1})
        with patch.object(ui, "jobs", return_value="one"):
            self.assertEqual(ui.dispatch(dict(data, action=dict(op="cancel", job=str(uuid4())))), "one")

    def test_adapter_is_not_a_general_cache_proxy(self):
        with self.assertRaises(ValueError):
            ui.team_api(dict(thread=str(uuid4()), op="clear"))
