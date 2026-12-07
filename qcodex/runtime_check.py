"""Exercise the installed LiteLLM against a local WebOS API fixture."""
from __future__ import annotations

from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
import queue
import copy
import re
import secrets
import subprocess
from pathlib import Path
import tempfile
import threading
import time
from urllib import request

import qcodex
import thinking_policy as thinking


def _answer(body: dict) -> str:
    return "".join(part.get("text", "") for item in body.get("output", [])
                   if item.get("type") == "message" for part in item.get("content", [])
                   if part.get("type") == "output_text").strip()


@contextmanager
def fixture_upstream():
    calls: list[dict] = []
    receipt = "receipt-local-7ea1f2d0"
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *_):
            pass

        def do_POST(self):
            # Count every inference attempt arriving at the fixture, including
            # rejected ones: an unauthorized proxy call must never get this far.
            raw = self.rfile.read(int(self.headers.get("Content-Length", 0)))
            try:
                body = json.loads(raw)
            except (ValueError, UnicodeDecodeError):
                body = {"_fixture_invalid_json": True}
            calls.append(body)
            if self.path != "/v1/chat/completions" or self.headers.get("Authorization") != "Bearer fixture-only-not-a-real-key":
                self.send_error(403)
                return
            if any(m.get("role") == "tool" for m in body.get("messages", [])):
                tool_message = next(m for m in body["messages"] if m.get("role") == "tool")
                if tool_message.get("tool_call_id") != "call_fixture" or receipt not in str(tool_message.get("content")):
                    self.send_error(400, "Tool continuation lost call ID or result")
                    return
                message = {"role": "assistant", "content": receipt}
                finish = "stop"
            elif any(t.get("function", {}).get("name") == "receipt" for t in body.get("tools", [])):
                message = {"role": "assistant", "content": None, "tool_calls": [
                    {"id": "call_fixture", "type": "function", "function": {
                        "name": "receipt", "arguments": '{"name":"fixture"}'}}]}
                finish = "tool_calls"
            else:
                message = {"role": "assistant", "content": "connected"}
                finish = "stop"
            common = {"id": "chatcmpl-local-fixture-" + str(len(calls)), "created": int(time.time()), "model": body["model"]}
            self.send_response(200)
            if body.get("stream"):
                self.send_header("Content-Type", "text/event-stream")
                self.end_headers()
                for delta, done in (({"role": "assistant", "content": "con"}, None),
                                    ({"content": "nected"}, None), ({}, "stop")):
                    packet = {**common, "object": "chat.completion.chunk", "choices": [
                        {"index": 0, "delta": delta, "finish_reason": done}]}
                    self.wfile.write(("data: " + json.dumps(packet) + "\n\n").encode())
                    self.wfile.flush()
                self.wfile.write(b"data: [DONE]\n\n")
                self.wfile.flush()
            else:
                payload = {**common, "object": "chat.completion", "choices": [
                    {"index": 0, "message": message, "finish_reason": finish}],
                    "usage": {"prompt_tokens": 20, "completion_tokens": 10, "total_tokens": 30}}
                content = json.dumps(payload).encode()
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(content)))
                self.end_headers()
                self.wfile.write(content)
    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    server.daemon_threads = True
    worker = threading.Thread(target=server.serve_forever, daemon=True)
    worker.start()
    try:
        yield f"http://127.0.0.1:{server.server_port}/v1", calls, receipt
    finally:
        server.shutdown()
        server.server_close()
        worker.join(timeout=3)



def _auth_denial(status: int, body: object) -> str | None:
    """Classify a protected-route denial, not just any unsuccessful request.

    LiteLLM 1.109.1 accepts its master key without a database. An unknown key
    falls through to the virtual-key path, which raises HTTP 400 with the
    typed `no_db_connection` error when no database is configured. That is a
    denial, not successful authentication. A bare/generic 400 is NOT accepted.
    """
    if isinstance(body, dict) and any(body.get(k) for k in ("data", "output", "choices")):
        return None  # Protected data in a nominal error is still a failure.
    if status in (401, 403):
        return "credential rejected"
    err = body.get("error") if isinstance(body, dict) else None
    if (status == 400 and isinstance(err, dict)
            and err.get("type") == "no_db_connection"
            and err.get("message") == "No connected db."
            and err.get("code") in (400, "400")):
        return "unknown key rejected; database-free master-key mode"
    return None


def _auth_diagnostic(status: int, body: object, secrets_to_hide: tuple[str, ...]) -> str:
    # Redact BEFORE truncation so a prefix of a truncated secret cannot leak.
    text = json.dumps(body, ensure_ascii=True, default=str)
    for secret in sorted((s for s in secrets_to_hide if s), key=len, reverse=True):
        text = text.replace(secret, "[REDACTED]")
    text = re.sub(r"(?i)Bearer\s+[^\s\"\\]+", "Bearer [REDACTED]", text)
    text = re.sub(r"\b(?:sk-|nvapi-)[A-Za-z0-9_.-]+", "[REDACTED]", text)
    return f"HTTP {status}; response={text[:1200]}"


def verify_gateway_auth(base: str, token: str, models: list[dict], calls: list[dict]) -> None:
    """Valid credential works; absent/wrong credentials expose no data or inference.

    All POST requests are well-formed synthetic generations to the local fixture.
    A 400/404/422 caused by a malformed payload is not evidence of authentication.
    Positive controls and the observed fixture calls disambiguate that case.
    """
    model = models[0]["id"]
    code, body = qcodex.http_json(base + "/models", token, timeout=15)
    ids = {m.get("id") for m in body.get("data", [])} if isinstance(body, dict) else set()
    if code != 200 or ids != {m["id"] for m in models}:
        raise RuntimeError("Gateway auth positive control (model list) failed: "
                           + _auth_diagnostic(code, body, (token,)))
    payload = {"model": model, "input": "Reply connected.", "stream": False}
    before = len(calls)
    code, body = qcodex.http_json(base + "/responses", token, payload, 60)
    if code != 200 or _answer(body) != "connected" or len(calls) <= before:
        raise RuntimeError("Gateway auth positive control (inference) failed: "
                           + _auth_diagnostic(code, body, (token,)))
    wrong = "sk-qcodex-invalid-" + secrets.token_hex(32)
    credentials = (("missing", None), ("malformed", "wrong-token"), ("wrong key", wrong))
    routes = (("GET /v1/models", "/models", None),
              ("POST /v1/responses", "/responses", payload),
              ("POST /v1/responses (stream)", "/responses", {**payload, "stream": True}))
    for route_label, suffix, data in routes:
        for credential_label, credential in credentials:
            before = len(calls)
            try:
                code, body = qcodex.http_json(base + suffix, credential, data, 15)
            except (OSError, ValueError) as exc:
                raise RuntimeError(f"Gateway auth check {route_label} [{credential_label}] "
                                   f"could not obtain a rejection ({type(exc).__name__}); "
                                   "refusing to activate this runtime.") from None
            denial = _auth_denial(code, body)
            forwarded = len(calls) - before
            if denial is None or forwarded:
                raise RuntimeError(f"Gateway auth check failed: {route_label} [{credential_label}]; "
                                   + _auth_diagnostic(code, body, (token, wrong, "wrong-token"))
                                   + f"; fixture requests added={forwarded}. "
                                   "Expected a credential denial before any upstream inference. "
                                   "No authentication check was bypassed.")
            print(f"PASS auth: {route_label} [{credential_label}] -> HTTP {code}; "
                  f"{denial}; no upstream request.", flush=True)
    # Authentication tests must not poison the legitimate session or merely
    # succeed because the gateway became unavailable.
    code, body = qcodex.http_json(base + "/models", token, timeout=15)
    ids = {m.get("id") for m in body.get("data", [])} if isinstance(body, dict) else set()
    if code != 200 or ids != {m["id"] for m in models}:
        raise RuntimeError("Gateway failed the post-rejection authenticated control: "
                           + _auth_diagnostic(code, body, (token,)))

def check_runtime(venv: Path, models: list[dict], codex_binary: str | None = None,
                  compaction: bool = False) -> None:
    """Test actual installed gateway with synthetic messages; no external inference."""
    modalities = {m["slug"]: m["input_modalities"] for m in qcodex.catalog_payload(models)["models"]}
    for tier in ("xslow", "slow", "fast", "xfast"):
        expected = ["text"] if tier == "xslow" else ["text", "image"]
        if modalities.get(f"qwen4-{tier}") != expected:
            raise RuntimeError(f"Incorrect catalog input modalities for qwen4-{tier}")
    print("PASS: slow, fast and xfast accept image attachments. The xslow tier accepts text.")
    # Exercise omission AND an explicit per-model allowance in the same bridge.
    models = copy.deepcopy(models)
    for m in models:
        m["output_tokens"] = None
    models[-1]["output_tokens"] = 16384
    with fixture_upstream() as (upstream, calls, receipt):
        with tempfile.TemporaryDirectory(prefix="qcodex-check-") as name:
            with qcodex.bridge(models, "fixture-only-not-a-real-key", Path(name), venv,
                               timeout=60, upstream=upstream) as (port, token):
                base = f"http://127.0.0.1:{port}/v1"
                verify_gateway_auth(base, token, models, calls)
                model = models[0]["id"]
                code, result = qcodex.http_json(base + "/responses", token,
                    {"model": model, "input": "Reply connected.", "stream": False}, 60)
                if code != 200 or _answer(result) != "connected":
                    raise RuntimeError(f"Local Responses text translation failed (HTTP {code}): {str(result)[:700]}")
                tools = [{"type": "function", "name": "receipt", "description": "Return a local receipt.",
                          "parameters": {"type": "object", "properties": {"name": {"type": "string"}},
                                         "required": ["name"], "additionalProperties": False}}]
                prompt = [{"role": "user", "content": "Call receipt for fixture and repeat the receipt."}]
                code, result = qcodex.http_json(base + "/responses", token,
                    {"model": model, "input": prompt, "tools": tools, "stream": False}, 60)
                function_calls = [i for i in result.get("output", []) if i.get("type") == "function_call"]
                if code != 200 or len(function_calls) != 1 or function_calls[0].get("name") != "receipt":
                    raise RuntimeError(f"Local function-call translation failed (HTTP {code})")
                call = function_calls[0]
                if json.loads(call.get("arguments", "{}")) != {"name": "fixture"}:
                    raise RuntimeError("Local function arguments changed during translation")
                followup = prompt + result["output"] + [{"type": "function_call_output",
                    "call_id": call["call_id"], "output": json.dumps({"receipt": receipt})}]
                code, final = qcodex.http_json(base + "/responses", token,
                    {"model": model, "input": followup, "tools": tools, "stream": False}, 60)
                if code != 200 or _answer(final) != receipt:
                    raise RuntimeError(f"Local tool-result translation failed (HTTP {code})")
                stream_answer(base + "/responses", token,
                              {"model": model, "input": "Reply connected.", "stream": True})
                if codex_binary:
                    isolated_home = Path(name) / "codex-home"
                    isolated_home.mkdir(mode=0o700)
                    catalog = Path(name) / "models.json"
                    qcodex.write_json(catalog, qcodex.catalog_payload(models))
                    env = os.environ.copy()
                    env.update(CODEX_HOME=str(isolated_home), QCODEX_LOCAL_TOKEN=token)
                    for secret_name in ("WEBOS_API_KEY", "NVIDIA_API_KEY", "NVIDIA_NIM_API_KEY", "OPENAI_API_KEY"):
                        env.pop(secret_name, None)
                    command = qcodex.codex_command(codex_binary, port, catalog, model,
                        ["exec", "--skip-git-repo-check", "--sandbox", "read-only", "--json",
                         "Reply with exactly connected. Do not call any tools."], 60)
                    result = subprocess.run(command, cwd=name, env=env, capture_output=True,
                                            text=True, timeout=90)
                    if result.returncode or "connected" not in result.stdout:
                        details = (result.stderr + result.stdout)[-1600:].replace(token, "[REDACTED]")
                        raise RuntimeError("Installed Codex failed the synthetic gateway test: " + details)
                    print("PASS: installed Codex accepted the catalog/provider and completed a synthetic turn.")
                default_calls = list(calls)
                for called in default_calls:
                    assert_output(called, None)
                # Test every configured route, not only the first model.
                for routed in models[1:]:
                    before = len(calls)
                    status, answer = qcodex.http_json(base + "/responses", token,
                        {"model": routed["id"], "input": "Reply connected.", "stream": False}, 60)
                    if status != 200 or _answer(answer) != "connected" or len(calls) <= before:
                        raise RuntimeError(f"Local routing failed for {routed['alias']} (HTTP {status})")
                    if calls[-1].get("model") != routed["id"]:
                        raise RuntimeError("Gateway changed an upstream model ID")
                    assert_output(calls[-1], routed.get("output_tokens"))
                # An explicit Responses request field must survive translation.
                status, answer = qcodex.http_json(base + "/responses", token,
                    {"model": model, "input": "Reply connected.", "stream": False,
                     "max_output_tokens": 1234}, 60)
                if status != 200 or _answer(answer) != "connected":
                    raise RuntimeError("Explicit request output override failed")
                assert_output(calls[-1], 1234)
                # Every advertised effort must survive the REAL LiteLLM HTTP path.
                # Switch models and back in one gateway to catch cross-model leakage.
                for routed in models:
                    for choice in thinking.selectors(routed):
                        selector = choice["effort"]
                        before = len(calls)
                        status, answer = qcodex.http_json(base + "/responses", token,
                            {"model": routed["id"], "input": "Reply connected.", "stream": False,
                             "reasoning": {"effort": selector}}, 60)
                        if status != 200 or _answer(answer) != "connected" or len(calls) != before + 1:
                            raise RuntimeError(f"Thinking translation failed: {routed['alias']} {selector} HTTP {status}: {str(answer)[:800]}")
                        assert_thinking(calls[-1], thinking.parameters(routed, selector))
                        assert_output(calls[-1], routed.get("output_tokens"))
                    # Final provider-default request must not inherit the prior selection.
                    status, answer = qcodex.http_json(base + "/responses", token,
                        {"model": routed["id"], "input": "Reply connected.", "stream": False,
                         "reasoning": {"effort": "provider"}}, 60)
                    if status != 200:
                        raise RuntimeError("Provider-default restoration failed")
                    assert_thinking(calls[-1], {})
                routed = models[-1]
                stream_answer(base + "/responses", token, {
                    "model": routed["id"], "input": "Reply connected.", "stream": True,
                    "reasoning": {"effort": "high"}})
                assert_thinking(calls[-1], thinking.parameters(routed, "high"))
                before = len(calls)
                status, _ = qcodex.http_json(base + "/responses", token, {
                    "model": routed["id"], "input": "Reply connected.", "stream": False,
                    "reasoning": {"effort": "high@12288"}}, 60)
                if status != 400 or len(calls) != before:
                    raise RuntimeError("An unsupported numeric budget reached inference")
                if codex_binary:
                    # Actual Codex emits both a native named effort and a custom
                    # numeric selector; absence is not accepted as a successful UI test.
                    for alias, selector in (("fast", "low"), ("xfast", "xhigh")):
                        routed = next(m for m in models if m['alias']==alias)
                        before = len(calls)
                        command = qcodex.codex_command(codex_binary, port, catalog, routed['id'],
                            ["-c", "model_reasoning_effort=" + json.dumps(selector),
                             "exec", "--skip-git-repo-check", "--sandbox", "read-only", "--json",
                             "Reply with exactly connected. Do not call any tools."], 60)
                        result = subprocess.run(command, cwd=name, env=env, capture_output=True,
                                                text=True, timeout=90)
                        if result.returncode or "connected" not in result.stdout or len(calls)<=before:
                            detail=(result.stderr+result.stdout)[-1600:].replace(token,"[REDACTED]")
                            raise RuntimeError(f"Installed Codex cannot emit {alias} effort {selector}: {detail}")
                        for call in calls[before:]:
                            assert_thinking(call, thinking.parameters(routed,selector))
                            assert_output(call, routed.get('output_tokens'))
                    print("PASS: installed Codex emitted low and xhigh effort selections through LiteLLM.")
                if codex_binary and compaction:
                    check_compaction(codex_binary, port, token, models, Path(name), calls)
                minimum_calls = 10 if codex_binary else 9
                if len(calls) < minimum_calls:
                    raise RuntimeError(f"Expected at least {minimum_calls} synthetic upstream requests, observed {len(calls)}")
                if any(c.get("model") not in {m["id"] for m in models} for c in calls):
                    raise RuntimeError("Gateway changed the upstream model ID")
    print("PASS: loopback text/streaming/tools/auth, four routes, all thinking choices, numeric budget rejection, output omission and explicit overrides.")


def stream_answer(url: str, token: str, payload: dict) -> None:
    req = request.Request(url, data=json.dumps(payload).encode(),
                          headers={"Authorization": "Bearer " + token, "Content-Type": "application/json"})
    pieces = []
    completed = False
    with qcodex.local_opener().open(req, timeout=60) as stream:
        for raw in stream:
            line = raw.decode().strip()
            if line.startswith("data:") and line[5:].strip() != "[DONE]":
                packet = json.loads(line[5:])
                if packet.get("type") == "response.output_text.delta":
                    pieces.append(packet.get("delta", ""))
                if packet.get("type") == "response.completed":
                    completed = True
    if "".join(pieces) != "connected" or not completed:
        raise RuntimeError("Local streaming Responses translation was incomplete")


def assert_thinking(payload: dict, expected: dict) -> None:
    found = {key: payload[key] for key in ("reasoning_effort", "reasoning_budget", "chat_template_kwargs") if key in payload}
    if found != expected or "reasoning" in payload or "thinking" in payload:
        raise RuntimeError(f"Thinking wire contract failed: expected {expected}, observed {found}. "
                           "Refusing to activate a bridge that drops or changes a selected control.")


def assert_output(payload: dict, expected: int | None) -> None:
    """Wire-level assertion, not a claim based only on our generated config."""
    fields = {key: payload[key] for key in ("max_tokens", "max_completion_tokens", "max_output_tokens")
              if key in payload}
    if expected is None and fields:
        raise RuntimeError(f"Provider-default contract violated: outgoing request contains {fields}. "
                           "Refusing to activate a bridge that silently injects an output limit.")
    if expected is not None and fields != {"max_tokens": expected}:
        raise RuntimeError(f"Output override did not reach the upstream Chat Completions request: "
                           f"expected max_tokens={expected}, observed {fields}")


def check_compaction(binary: str, port: int, token: str, models: list[dict],
                     directory: Path, calls: list[dict]) -> None:
    """Manual native compaction via documented app-server API and local fixture.

    This tests the compaction transport, NOT a live 400K/1M context or summary
    quality. Automatic scheduling remains a Codex responsibility.
    """
    home = directory / "compaction-home"
    home.mkdir(mode=0o700)
    catalog = directory / "compaction-models.json"
    qcodex.write_json(catalog, qcodex.catalog_payload(models))
    selected = models[0]["id"]
    command = qcodex.codex_command(binary, port, catalog, selected, [], 60)
    # App-server takes the model in thread/start, not its CLI interface.
    command = command[:-2] + ["app-server"]
    env = os.environ.copy()
    env.update(CODEX_HOME=str(home), QCODEX_LOCAL_TOKEN=token)
    for secret_name in ("WEBOS_API_KEY", "NVIDIA_API_KEY", "NVIDIA_NIM_API_KEY", "OPENAI_API_KEY"):
        env.pop(secret_name, None)
    log_path = directory / "app-server.log"
    with log_path.open("w") as log:
        log_path.chmod(0o600)
        proc = subprocess.Popen(command, cwd=directory, env=env, stdin=subprocess.PIPE,
                                stdout=subprocess.PIPE, stderr=log, text=True, bufsize=1)
        incoming = queue.Queue()
        def reader():
            try:
                for line in proc.stdout:
                    incoming.put(json.loads(line))
            except (ValueError, OSError) as exc:
                incoming.put({"reader_error": str(exc)})
            finally:
                incoming.put(None)
        worker = threading.Thread(target=reader, daemon=True)
        worker.start()
        events = []
        deadline = time.monotonic() + 120
        def send(body):
            proc.stdin.write(json.dumps(body) + "\n")
            proc.stdin.flush()
        def receive():
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                raise RuntimeError("Local Codex compaction check timed out")
            try:
                message = incoming.get(timeout=remaining)
            except queue.Empty:
                raise RuntimeError("Local Codex compaction check timed out") from None
            if message is None:
                raise RuntimeError("Codex app-server closed before its compaction check completed")
            if message.get("reader_error") or message.get("error"):
                raise RuntimeError("Codex app-server check: " + str(message)[:1200])
            if message.get("method") == "error":
                raise RuntimeError("Codex compaction event error: " + str(message.get("params"))[:1200])
            if "method" in message and "id" in message:
                send({"id": message["id"], "error": {"code": -32601,
                      "message": "No tool execution or approvals in synthetic check"}})
                raise RuntimeError("Unexpected server request during a synthetic no-tools check")
            events.append(message)
            return message
        counter = 0
        def rpc(method, params):
            nonlocal counter
            counter += 1
            identifier = counter
            send({"id": identifier, "method": method, "params": params})
            while True:
                result = receive()
                if result.get("id") == identifier:
                    return result.get("result", {})
        def await_turn(start):
            cursor = start
            while True:
                while cursor < len(events):
                    event = events[cursor]
                    cursor += 1
                    if event.get("method") == "turn/completed":
                        if event.get("params", {}).get("turn", {}).get("status") != "completed":
                            raise RuntimeError("Synthetic Codex turn failed: " + str(event)[:1200])
                        return
                receive()
        try:
            rpc("initialize", {"clientInfo": {"name": "qcodex_local_check", "version": qcodex.VERSION}})
            send({"method": "initialized", "params": {}})
            result = rpc("thread/start", {"model": selected, "modelProvider": qcodex.PROVIDER,
                         "cwd": str(directory), "approvalPolicy": "never", "sandbox": "read-only"})
            thread_id = result["thread"]["id"]
            start = len(events)
            rpc("turn/start", {"threadId": thread_id,
                "input": [{"type": "text", "text": "Reply connected. Do not call tools."}]})
            await_turn(start)
            start = len(events)
            before = len(calls)
            rpc("thread/compact/start", {"threadId": thread_id})
            await_turn(start)
            if not any(e.get("method") == "item/completed" and
                       e.get("params", {}).get("item", {}).get("type") == "contextCompaction"
                       for e in events[start:]):
                raise RuntimeError("No completed native contextCompaction item was observed")
            if len(calls) <= before:
                raise RuntimeError("Compaction produced no request to the local Chat Completions fixture")
            for call in calls[before:]:
                assert_output(call, None)
            print("PASS: installed Codex manual compaction traversed the local Responses-to-Chat bridge.")
        except (RuntimeError, KeyError, OSError) as exc:
            tail = log_path.read_text(errors="replace")[-1200:].replace(token, "[REDACTED]")
            raise RuntimeError(str(exc).replace(token, "[REDACTED]") + "\n" + tail) from None
        finally:
            qcodex.stop_process(proc)
            if proc.stdin: proc.stdin.close()
            worker.join(timeout=3)
            if proc.stdout: proc.stdout.close()
