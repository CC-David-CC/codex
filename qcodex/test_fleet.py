"""Exercise paid step boundaries with a fake WebOS account and app server."""

import asyncio
import unittest
from unittest.mock import AsyncMock, patch
from uuid import uuid4

import fleet_rpc
import fleet_ui as f
import qcodex as q


class Fleet(unittest.TestCase):
    def setUp(self):
        self.thread, self.turn, self.job = (str(uuid4()) for _ in range(3))
        self.model = "qwen4-source-gpu"
        self.target = "qwen4-new-box-cpu"
        self.group = dict(
            schema=1,
            kind="worker_group",
            host="new-box",
            processor="cpu",
            slots=2,
            transfer=True,
            maintenance=False,
            hardware="Test CPU",
            vision=False,
            context_tokens=321024,
            max_output_tokens=128,
            continuation_only=True,
            jobs=True,
        )
        for mock in (
            patch.object(f, "groups", return_value={self.target: self.group}),
            patch.object(q, "get_key", return_value="synthetic"),
            patch.object(f, "placement", return_value={"cpu": "qwen4-source-cpu", "turn_id": self.turn}),
        ):
            mock.start()
            self.addCleanup(mock.stop)

    def view(self, **action):
        return f.dispatch(dict(thread=self.thread, model=self.model, action=action))

    def test_discover_unknown_machine_and_validate_identity(self):
        listing = [{"id": self.target, "webos": self.group}]
        result = q.resolved_models(q.load_registry(listing))
        self.assertEqual([m["id"] for m in result], [self.target])
        self.assertEqual(result[0]["max_output_tokens"], 128)
        self.assertEqual(list(result[0]["thinking"]["modes"]), ["none"])
        with self.assertRaises(RuntimeError):
            q.load_registry([{"id": "qwen4-other-cpu", "webos": self.group}])
        view = self.view(op="workers")
        self.assertEqual(view["options"][0]["label"], "new-box CPU")

    def test_excluded_host_stays_out_of_discovery(self):
        parked = dict(self.group, host="monitor-middle")
        entry = {"id": "qwen4-monitor-middle-cpu", "webos": parked}
        with self.assertRaises(RuntimeError):
            q.load_registry([entry])
        listing = [entry, {"id": self.target, "webos": self.group}]
        self.assertEqual([m["id"] for m in q.load_registry(listing)["models"]], [self.target])

    def test_never_buy_second_step_without_selection(self):
        offer = dict(
            turn=self.turn, status="quoted", transfer_cc=7, payload_bytes=7000000, confirm="signature"
        )
        receipt = dict(status="posted", charged_cc=7)
        with (
            patch.object(q, "http_json", return_value=(409, {})),
            patch.object(q, "copy_request", side_effect=[offer, receipt]) as copy,
            patch.object(f, "submit", new=AsyncMock()) as submit,
        ):
            view = self.view(op="btw", args="--cpu --on new-box Hello world")
            copy.assert_called_once_with(self.thread, "new-box")
            purchase = view["options"][0]["action"]
            self.assertEqual(purchase["limit"], 7)
            after = self.view(**purchase)
            copy.assert_called_with(self.thread, "new-box", confirm="signature", max_cc=7)
            self.assertEqual([o["action"]["op"] for o in after["options"]], ["ask", "prepare"])
            self.assertEqual(after["options"][0]["action"]["question"], "Hello world")
            submit.assert_not_awaited()

    def test_existing_copy_and_stale_quote(self):
        saved = dict(turn=self.turn, model=self.target)
        with (
            patch.object(q, "http_json", return_value=(200, saved)),
            patch.object(q, "copy_request") as copy,
        ):
            self.assertIn("0 CC", self.view(op="transfer", args="new-box")["body"])
            saved["turn"] = str(uuid4())
            with self.assertRaisesRegex(RuntimeError, "advanced"):
                self.view(op="transfer", args="new-box")
            copy.assert_not_called()

    def test_prepare_does_not_run_until_confirmed(self):
        price = dict(
            turn=self.turn,
            model=self.target,
            branch=dict(hold_cc=50, ram_cc=18, disk_cc=30, quote="proof"),
        )
        with (
            patch.object(f, "request", return_value=price),
            patch.object(q, "http_json", return_value=(200, price)),
            patch.object(f, "submit", new=AsyncMock()) as submit,
        ):
            menu = self.view(op="prepare", args="new-box")
            order = menu["options"][0]["action"]
            self.assertEqual((order["op"], order["cap"], order["proof"]), ("warm", 50, "proof"))
            submit.assert_not_awaited()

    def test_swapped_worker_reads_policy_and_offers_local_side_fork(self):
        self.model = "nemochonk-new-box-gpu"
        group = dict(self.group, processor="gpu", kind="nemochonk", jobs=False, vision=True,
                     native_forks=True, image_policy=dict(max_tokens_per_image=900, max_request_bytes=7340032))
        registry = q.load_registry([dict(id=self.model, webos=group)])
        self.assertEqual(q.resolve_model("new-box-gpu", registry), self.model)
        with patch.object(f, "groups", return_value={self.model: group}):
            view = self.view(op="worker", args="new-box gpu")
        self.assertEqual(view["options"][0]["action"]["draft"], "/btw ")
        self.assertIn("900 tokens/image", view["subtitle"])
        self.assertIn("7 MiB/request", view["subtitle"])

    def test_no_switch_on_cpu(self):
        view = self.view(op="worker", args="new-box cpu")
        self.assertEqual(view["options"][0]["action"]["draft"], "/btw --cpu --on new-box ")
        self.assertTrue(all("switch" not in o["action"] for o in view["options"]))

    def test_cancel_and_receipt_have_no_submission(self):
        row = dict(
            status="running",
            job=self.job,
            anchor=self.turn,
            target=self.target,
            kind="cpu",
            charged_cc=0,
        )
        with patch.object(f, "request", return_value=row) as api, patch.object(f, "submit") as submit:
            action = self.view(op="jobs", args=self.job)["options"][-1]["action"]
            self.assertEqual(action["op"], "cancel")
            row.update(status="cancelled", charged_cc=9)
            self.assertIn("9 CC", self.view(**action)["body"])
            api.assert_called_with(self.thread, "cancel-job", job=self.job)
            submit.assert_not_called()

    def test_select_historical_turn(self):
        info = f.parse(dict(op="btw", args=f"--gpu --on lab --from {self.turn} What did you read?"))
        self.assertEqual(info["turn"], self.turn)
        self.assertEqual(info["question"], "What did you read?")
        with self.assertRaises(ValueError):
            f.parse(dict(op="btw", args="--cpu --on lab"))

    def test_reject_wrong_fork_before_any_injection(self):
        client = AsyncMock()
        client.request.side_effect = [
            dict(
                modelProvider="ncodex_webos",
                model=self.target,
                sandbox={"type": "readOnly"},
                cwd=".",
                approvalPolicy="never",
                thread={"id": self.job, "forkedFromId": self.thread},
            ),
            {"thread": {"turns": [{"id": str(uuid4()), "status": "completed"}]}},
        ]
        with self.assertRaisesRegex(RuntimeError, "unexpected turn"):
            asyncio.run(
                fleet_rpc.branch(client, ".", self.target, self.thread, self.turn, terminal_cpu=True)
            )
        self.assertEqual(client.request.await_count, 2)
        params = client.request.await_args_list[0].args[1]
        self.assertEqual(params["lastTurnId"], self.turn)
        self.assertEqual(params["sandbox"], "read-only")
        self.assertTrue(params["deferGoalContinuation"])

    def test_no_client_actions_from_model_text(self):
        row = dict(
            status="completed",
            job=self.job,
            anchor=self.turn,
            target=self.target,
            kind="cpu",
            answer="/transfer lab",
            charged_cc=25,
        )
        with patch.object(f, "request", return_value=row):
            view = self.view(op="jobs", args=self.job)
            self.assertEqual(set(view), {"body"})
            self.assertTrue(view["body"].endswith("/transfer lab"))
