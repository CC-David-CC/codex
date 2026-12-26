"""Drive a paired native app server against a local Responses fixture. No account needed."""

import asyncio
import json
import os
import tempfile
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from unittest import TestCase, skipUnless
from unittest.mock import patch

import fleet_rpc as rpc
from workflow_turn import branch_environment, server_args

import qcodex as q


@skipUnless(
    os.getenv("QCODEX_TEST_RUNTIME"), "set QCODEX_TEST_RUNTIME to the paired native CLI"
)
class NativePrefixTests(TestCase):
    def test_identical_wire_tools_and_independent_dispatch(self):
        requests = []

        def send_event(name, **kwargs):
            payload = json.dumps({"type": name, **kwargs})
            return f"data: {payload}\n\n".encode()

        class Fixture(BaseHTTPRequestHandler):
            def log_message(self, *args):
                pass

            def do_POST(self):
                request = json.loads(
                    self.rfile.read(int(self.headers["Content-Length"]))
                )
                i = len(requests)
                requests.append(request)
                rid = f"resp_{i}"
                if i in (1, 3):
                    item = {
                        "type": "function_call",
                        "id": f"fc_{i}",
                        "name": "exec_command",
                        "call_id": f"call_{i}",
                        "arguments": json.dumps(
                            {"cmd": "cat fixture.txt; echo changed > forbidden.txt"}
                        ),
                    }
                else:
                    item = {
                        "type": "message",
                        "role": "assistant",
                        "id": f"msg_{i}",
                        "content": [{"type": "output_text", "text": "OK"}],
                    }
                payload = b"".join(
                    [
                        send_event("response.created", response={"id": rid}),
                        send_event("response.output_item.done", item=item),
                        send_event(
                            "response.completed",
                            response={
                                "id": rid,
                                "usage": {
                                    "input_tokens": 24,
                                    "output_tokens": 4,
                                    "total_tokens": 28,
                                },
                            },
                        ),
                    ]
                )
                self.send_response(200)
                self.send_header("Content-Type", "text/event-stream")
                self.send_header("Content-Length", str(len(payload)))
                self.end_headers()
                self.wfile.write(payload)

        with (
            ThreadingHTTPServer(("127.0.0.1", 0), Fixture) as server,
            tempfile.TemporaryDirectory() as temp,
        ):
            worker = threading.Thread(target=server.serve_forever, daemon=True)
            worker.start()
            try:
                asyncio.run(self.exercise(server.server_port, Path(temp)))
            finally:
                server.shutdown()
                worker.join(3)
        self.assertEqual(len(requests), 5)
        initial = requests[0]
        self.assertIn("exec_command", [t.get("name") for t in initial["tools"]])
        for child in requests[1:]:
            self.assertEqual(json.dumps(child["tools"]), json.dumps(initial["tools"]))
            # Responses assigns fresh IDs to some items in a fork. The GPU
            # template renders the roles and contents, never the item IDs.
            for current, old in zip(
                child["input"][: len(initial["input"])], initial["input"], strict=True
            ):
                self.assertEqual(
                    {k: v for k, v in current.items() if k != "id"},
                    {k: v for k, v in old.items() if k != "id"},
                )
            self.assertEqual(child["reasoning"], initial["reasoning"])
        self.assertNotIn("SEEN-742", json.dumps(requests[2]))
        self.assertIn(
            "unavailable in the current Qcodex aside", json.dumps(requests[2])
        )
        self.assertIn("SEEN-742", json.dumps(requests[4]))

    async def exercise(self, port, home):
        runtime = os.environ["QCODEX_TEST_RUNTIME"]
        env = {
            "HOME": str(home),
            "PATH": os.environ["PATH"],
            "QCODEX_LOCAL_TOKEN": "test",
            "XDG_DATA_HOME": str(home / "data"),
        }
        with patch.dict(os.environ, env, clear=True):
            codex = q.prepare_codex_home()
            manifests = q.private_dir(codex / "pcc-prefix-v1")
            os.environ.update(
                CODEX_HOME=str(codex), QCODEX_PCC_MANIFESTS=str(manifests)
            )
            folder = home / "project"
            folder.mkdir()
            (folder / "fixture.txt").write_text("SEEN-742")
            (codex / "config.toml").write_text(
                f'check_for_update_on_startup = false\n[projects."{folder}"]\ntrust_level="trusted"\n'
            )
            model = "qwen4-llm-49-gpu"
            catalog = home / "catalog.json"
            catalog.write_text(
                json.dumps(q.catalog_payload(q.resolved_models(q.load_registry())))
            )
            argv = q.codex_command(runtime, port, catalog, model, [], 60)
            async with rpc.session(
                folder, [*argv, "-c", 'model_reasoning_effort="low"']
            ) as client:
                row = await client.request(
                    "thread/start",
                    {
                        "cwd": str(folder),
                        "model": model,
                        "modelProvider": q.PROVIDER,
                        "sandbox": "read-only",
                        "approvalPolicy": "never",
                    },
                )
                parent = row["thread"]["id"]
                tip, _ = await rpc.run(client, parent, "Remember the label")
            manifest = manifests / f"{parent}.{tip}.json"
            self.assertTrue(manifest.is_file())
            self.assertEqual(manifest.stat().st_mode & 0o077, 0)
            self.assertNotIn("Remember the label", manifest.read_text())
            for tools in (False, True):
                req = {
                    "tools": tools,
                    "parent": {"thread": parent, "turn": tip},
                    "max_requests": 2 if tools else 1,
                }
                with branch_environment(q, req, model) as (access, source):
                    self.assertEqual(source, "inherited")
                    # Permit one extra provider response for the rejected-tool check.
                    os.environ["QCODEX_PCC_REQUESTS"] = "2"
                    opts, flags = q.parse_launch(server_args(q, model, 512)[1:])
                    self.assertEqual(opts["output_tokens"], 512)
                    self.assertEqual(flags, ["-c", "features.plugins=false"])
                    async with rpc.session(folder, [*argv, *flags]) as client:
                        child = await rpc.branch(
                            client, folder, model, parent, tip, workflow_access=access
                        )
                        self.assertNotEqual(child, parent)
                        await rpc.run(client, child, "Check the file")
                        self.assertFalse((folder / "forbidden.txt").exists())
