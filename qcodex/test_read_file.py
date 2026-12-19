"""Exercise the installed QCodex file reader through its Responses transport, offline."""
import json
import os
from pathlib import Path
import subprocess
import tempfile
import threading
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import qcodex


class ReadFileTest(unittest.TestCase):
    def test_request_and_local_results(self):
        with tempfile.TemporaryDirectory() as tmp:
            work = Path(tmp)
            home = work / "home"
            home.mkdir(mode=0o700)
            source = work / "Game Renderer.kt"
            source.write_text("import java.nio.ByteBuffer\n")
            denied = work / "denied.txt"
            denied.write_text("private test sentinel")
            (work / "link-to-denied").symlink_to(denied)
            (work / "pages.txt").write_text("A" * 8191 + "🐧tail")
            (work / "binary").write_bytes(b"\x00\xff")
            (home / "config.toml").write_text(
                'approval_policy = "never"\ndefault_permissions = "reader"\n'
                '[permissions.reader.filesystem]\n":root" = "read"\n'
                f'{json.dumps(str(denied))} = "deny"\n'
            )
            cases = {
                "relative": {"path": source.name},
                "absolute": {"path": str(source)},
                "missing": {"path": "missing.txt"},
                "denied": {"path": denied.name},
                "symlink": {"path": "link-to-denied"},
                "binary": {"path": "binary"},
                "first_page": {"path": "pages.txt"},
                "next_page": {"path": "pages.txt", "byte_offset": 8191},
            }
            requests = []

            class Endpoint(BaseHTTPRequestHandler):
                def log_message(self, *_):
                    pass

                def do_POST(self):
                    requests.append(json.loads(self.rfile.read(int(self.headers["Content-Length"]))))
                    self.send_response(200)
                    self.send_header("Content-Type", "text/event-stream")
                    self.end_headers()
                    items = []
                    if len(requests) == 1:
                        items = [
                            {"type": "function_call", "call_id": name, "name": "read_file",
                             "arguments": json.dumps(args)} for name, args in cases.items()
                        ]
                    events = [{"type": "response.output_item.done", "item": item} for item in items]
                    response = {"id": f"resp_{len(requests)}"}
                    events.insert(0, {"type": "response.created", "response": response})
                    events.append({"type": "response.completed", "response": response})
                    for event in events:
                        self.wfile.write(f'data: {json.dumps(event)}\n\n'.encode())

            catalog = work / "catalog.json"
            models = qcodex.resolved_models(qcodex.load_registry())
            qcodex.write_json(catalog, qcodex.catalog_payload(models))
            with ThreadingHTTPServer(("127.0.0.1", 0), Endpoint) as server:
                threading.Thread(target=server.serve_forever, daemon=True).start()
                try:
                    cmd = qcodex.codex_command(
                        os.environ.get("QCODEX_TEST_BINARY") or qcodex.codex_binary(),
                        server.server_port, catalog, "nemochonk-llm-60-gpu",
                        ["exec", "--ephemeral", "--skip-git-repo-check", "Inspect the files."], 30,
                    )
                    run = subprocess.run(cmd, cwd=work, stdin=subprocess.DEVNULL, capture_output=True,
                                         env=dict(os.environ, CODEX_HOME=str(home), QCODEX_LOCAL_TOKEN="fixture"),
                                         text=True, timeout=90)
                finally:
                    server.shutdown()
            self.assertEqual(run.returncode, 0, run.stderr)
            self.assertEqual(len(requests), 2, run.stderr)
            readers = [t for t in requests[0]["tools"] if t.get("name") == "read_file"]
            self.assertEqual(len(readers), 1, "QCodex must advertise exactly one plain read_file tool")
            reader = readers[0]
            self.assertEqual(reader["type"], "function")
            self.assertEqual(reader["parameters"]["required"], ["path"])
            self.assertEqual(reader["parameters"]["properties"]["path"]["type"], "string")
            results = {i["call_id"]: i["output"] for i in requests[1]["input"]
                       if i.get("type") == "function_call_output"}
            self.assertEqual(set(results), set(cases))
            for name in ("relative", "absolute"):
                self.assertEqual(results[name], source.read_text())
            for name in ("missing", "denied", "symlink", "binary"):
                self.assertIn("Cannot read", results[name])
                self.assertNotIn("private test sentinel", results[name])
            self.assertTrue(results["first_page"].startswith("A" * 8191))
            self.assertIn("byte_offset=8191", results["first_page"])
            self.assertEqual(results["next_page"], "🐧tail")


if __name__ == "__main__":
    unittest.main()
