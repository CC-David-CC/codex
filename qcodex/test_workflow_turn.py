import asyncio
import io
import json
import os
import tempfile
from contextlib import asynccontextmanager
from pathlib import Path
from unittest import TestCase
from unittest.mock import AsyncMock, patch
from uuid import uuid4

import workflow_turn as w

import qcodex as q


class WorkflowTests(TestCase):
    def setUp(self):
        self.thread, self.turn = str(uuid4()), str(uuid4())
        self.parent = {"thread": str(uuid4()), "turn": str(uuid4())}
        self.row = {
            "id": self.thread,
            "turns": [
                {
                    "id": self.turn,
                    "status": "completed",
                    "items": [
                        {
                            "type": "agentMessage",
                            "text": "final",
                            "phase": "final_answer",
                        },
                        {
                            "type": "agentMessage",
                            "text": "interim",
                            "phase": "commentary",
                        },
                    ],
                }
            ],
        }
        self.receipt = {
            "thread": self.thread,
            "turn": self.turn,
            "workers": ["model"],
            "pending": 0,
            "requests": 1,
            "completed": 1,
            "evaluated": 40,
            "resident": 80,
            "host_ram": 0,
            "local_disk": 0,
            "accepted": 80,
            "cc": 5,
        }

        @asynccontextmanager
        async def session(*args):
            yield None

        self.enterContext(patch.object(w.rpc, "session", session))
        self.enterContext(
            patch.object(w.rpc, "read_thread", AsyncMock(return_value=self.row))
        )
        self.enterContext(patch.object(q, "turn_usage", return_value=self.receipt))
        self.sent = self.enterContext(patch.object(w, "send"))

    def test_delivery_needs_acknowledgement_before_generation(self):
        ask = {
            "action": "run",
            "parent": self.parent,
            "max_tokens": 80,
            "prompt": "Work",
        }
        with (
            patch.object(
                w.rpc, "branch", AsyncMock(return_value=self.thread)
            ) as branch,
            patch.object(w.rpc, "run", AsyncMock()) as run,
            patch("sys.stdin", io.StringIO("other\n")),
        ):
            with self.assertRaisesRegex(RuntimeError, "acknowledgement"):
                asyncio.run(w.exchange(q, "model", ask))
            self.assertEqual(branch.await_args.args[-2:], tuple(self.parent.values()))
            self.sent.assert_called_once_with(
                "ready",
                thread=self.thread,
                model="model",
                access="text",
                prefix="legacy",
            )
            run.assert_not_awaited()
            q.turn_usage.assert_not_called()

    def test_exact_manifest_and_ephemeral_tool_mode(self):
        with (
            tempfile.TemporaryDirectory() as tmp,
            patch.object(q, "codex_home", return_value=Path(tmp)),
            patch.dict(os.environ, clear=True),
        ):
            args = {"parent": self.parent, "tools": True, "max_requests": 4}
            root = Path(tmp) / "pcc-prefix-v1"
            root.mkdir()
            path = root / f"{self.parent['thread']}.{self.parent['turn']}.json"
            path.write_text(json.dumps({"model": "target", "tools": []}))
            with w.branch_environment(q, args, "target") as result:
                self.assertEqual(result, ("read", "inherited"))
                self.assertEqual(
                    os.environ["QCODEX_PCC_FROM_TURN"], self.parent["turn"]
                )
                self.assertEqual(os.environ["QCODEX_PCC_REQUESTS"], "4")
            self.assertNotIn("QCODEX_PCC_ACCESS", os.environ)
            with (
                self.assertRaises(RuntimeError),
                w.branch_environment(q, args, "another"),
            ):
                pass
            with (
                self.assertRaises(ValueError),
                w.branch_environment(q, {**args, "tools": False}, "target"),
            ):
                pass

    def test_only_read_existing_completed_turn(self):
        request = {
            "action": "read",
            "thread": self.thread,
            "turn": self.turn,
            "max_tokens": 80,
        }
        with patch.object(w.rpc, "run", AsyncMock()) as run:
            asyncio.run(w.exchange(q, "model", request))
            run.assert_not_awaited()
            self.assertEqual(self.sent.call_args.kwargs["text"], "final")
            self.assertEqual(self.sent.call_args.kwargs["usage"]["cc"], 5)
            self.receipt.update(pending=1)
            with self.assertRaisesRegex(RuntimeError, "settled"):
                asyncio.run(w.exchange(q, "model", request))

    def test_read_does_not_use_another_turn_or_partial_answer(self):
        with self.assertRaises(RuntimeError):
            w.read_reply(self.row, self.thread, self.parent["turn"])
        self.row["turns"][0].update(status="inProgress")
        with self.assertRaises(RuntimeError):
            w.read_reply(self.row, self.thread, self.turn)
        self.row["turns"][0].update(status="failed")
        request = {
            "action": "read",
            "thread": self.thread,
            "turn": self.turn,
            "max_tokens": 80,
        }
        asyncio.run(w.exchange(q, "model", request))
        self.assertEqual(self.sent.call_args.kwargs["failed"], "output_limit")
        self.assertIsNone(self.sent.call_args.kwargs["text"])

    def test_settled_worker_rejection_is_terminal_without_a_completion(self):
        args = {
            "action": "read",
            "thread": self.thread,
            "turn": self.turn,
            "max_tokens": 80,
        }
        self.receipt.update(completed=0, cc=0, evaluated=0, resident=0, accepted=0)
        with self.assertRaisesRegex(RuntimeError, "settled"):
            asyncio.run(w.exchange(q, "model", args))
        self.row["turns"][0].update(
            status="failed",
            error={"message": "unexpected status 503 Service Unavailable: private URL"},
        )
        asyncio.run(w.exchange(q, "model", args))
        result = self.sent.call_args.kwargs
        self.assertEqual(result["failed"], "worker_unavailable")
        self.assertEqual(result["usage"]["completed"], 0)
        self.assertIsNone(result["text"])
        self.assertNotIn("private URL", str(result))
        self.receipt.update(pending=1)
        with self.assertRaisesRegex(RuntimeError, "settled"):
            asyncio.run(w.exchange(q, "model", args))

    def test_single_request_tool_limit_keeps_settled_usage(self):
        self.row["turns"][0]["items"] = [
            {"type": "commandExecution", "status": "completed", "command": "private"}
        ]
        args = {
            "action": "read",
            "thread": self.thread,
            "turn": self.turn,
            "tools": True,
            "max_tokens": 100,
            "max_requests": 1,
        }
        asyncio.run(w.exchange(q, "model", args))
        response = self.sent.call_args.kwargs
        self.assertEqual(response["failed"], "request_limit")
        self.assertEqual(response["usage"]["cc"], 5)
        self.assertIsNone(response["text"])
        self.assertEqual(
            response["tools"], [{"type": "commandExecution", "status": "completed"}]
        )

    def test_anchor_exports_only_identifiers(self):
        with patch.dict(os.environ, QCODEX_FLEET_REMOTE=""):
            args = {"action": "anchor", "model": "model", "thread": self.thread}
            asyncio.run(w.export(q, args))
            self.sent.assert_called_once_with(
                "anchor", thread=self.thread, turn=self.turn
            )
            asyncio.run(w.export(q, dict(args, action="export")))
            self.sent.assert_called_with(
                "answer", thread=self.thread, turn=self.turn, text="final"
            )
            q.turn_usage.assert_not_called()

    def test_upgrade_only_wraps_interactive_sessions(self):
        with (
            tempfile.TemporaryDirectory() as folder,
            patch.dict(os.environ, clear=True),
        ):
            program = Path(folder) / "workflows"
            os.environ["QCODEX_WORKFLOWS_BIN"] = str(program)
            self.assertIsNone(q.workflow_program([]))
            program.touch(mode=0o700)
            self.assertEqual(q.workflow_program([]), program)
            self.assertEqual(q.workflow_program(["resume", "--last"]), program)
            for mode in (
                "app-server",
                "exec",
                "mcp",
                "--help",
                "mcp_servers.workflows={}",
            ):
                self.assertIsNone(q.workflow_program([mode]))
            os.environ["QCODEX_WORKFLOWS"] = "off"
            self.assertIsNone(q.workflow_program([]))
