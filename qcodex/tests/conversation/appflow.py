"""Start, stop, interrupt and resume the actual app-server using its stdio protocol."""

import asyncio
import json
import os
import uuid

from aiohttp import web
from rapid import Local, setup, tool, validate

import qcodex as qc


def names(body):
    return [t["function"]["name"] for t in body.get("tools", [])]


class Fixtures(Local):
    def __init__(self):
        super().__init__()
        self.response = "normal"
        self.serial = 0
        self.script = []
        self.data = []
        self.waiting = asyncio.Event()
        self.continue_response = asyncio.Event()

    async def complete(self, request):
        data = await request.json()
        self.incoming.append(data)
        model = validate(data)
        self.serial += 1
        i = self.serial
        mode = self.response
        self.response = self.script.pop(0) if self.script else "normal"
        self.data.append((mode, model, request.headers.get("Idempotency-Key"), data))
        if mode == "hold":
            self.waiting.set()
            await self.continue_response.wait()
        if mode in ("account_busy", "tier_busy", "hard_busy", "bad", "quota", "capacity_wait_ended"):
            if mode == "hard_busy":
                self.response = mode
                self.waiting.set()
            code = {"hard_busy": "tier_busy", "bad": "invalid_request", "quota": "usage_limit_reached"}.get(
                mode, mode
            )
            return web.json_response(
                {"error": {"message": "Synthetic refusal", "code": code, "type": code}},
                status=400 if mode == "bad" else 429,
                headers={"Retry-After": "1"},
            )
        ident = "chatcmpl-" + str(uuid.uuid4())
        answer = {"content": "Ready sample " + str(i)}
        note = {"reasoning_content": "Consider sample " + str(i)}
        finish = "stop"
        parts = [answer]
        if isinstance(mode, tuple):
            name, args = mode
            assert name in ("mcp__weather__forecast", "mcp__files__open_document") and name in names(data)
            item = tool(0, name, args)
            item["id"] = f"choice_{i}"
            parts = [{"tool_calls": [item]}]
            finish = "tool_calls"
        if mode == "choice":
            parts = [{"content": "Which sample do you mean?"}]
        if mode == "reason":
            parts = [note]
        if mode == "both":
            parts = [note, answer]
        if mode == "compact":
            parts = [{"content": "STATE sample code SAGE42. The fixture was inspected. Continue here."}]
        if mode == "goal":
            # Direct names in earlier CLI builds became members of the goals
            # namespace in 0.179. Invoke exactly the name LiteLLM sent.
            offered = [name for name in names(data) if name in ("update_goal", "goals__update_goal")]
            assert len(offered) == 1, names(data)
            parts = [{"tool_calls": [tool(0, offered[0], {"status": "complete"})]}]
            finish = "tool_calls"
        if mode in ("tool", "parallel", "combo", "cut", "length", "bogus", "wait"):
            assert "exec_command" in names(data), names(data)[:12]
            calls = [
                tool(x, "exec_command", {"cmd": f"printf 'MARK{x}\\000END{x}'"})
                for x in range(2 if mode in ("parallel", "combo") else 1)
            ]
            for c in calls:
                c["id"] += "_" + str(i)
            finish = "tool_calls"
            if mode in ("cut", "length", "bogus", "wait"):
                calls[0]["function"]["arguments"] = '{"cmd":"printf'
                if mode == "length":
                    finish = "length"
            parts = ([note, answer] if mode == "combo" else []) + [{"tool_calls": calls}]
        res = web.StreamResponse(headers={"Content-Type": "text/event-stream"})
        await res.prepare(request)
        try:
            for delta in [{"role": "assistant"}, *parts, {}]:
                if not delta and mode in ("cut", "wait"):
                    self.waiting.set()
                    if mode == "wait":
                        await self.continue_response.wait()
                    return res
                block = {
                    "model": model,
                    "id": ident,
                    "object": "chat.completion.chunk",
                    "created": 1,
                    "choices": [{"delta": delta, "index": 0, "finish_reason": None if delta else finish}],
                }
                await res.write(b"data: " + json.dumps(block).encode() + b"\n\n")
            await res.write(b"data: [DONE]\n\n")
        except ConnectionResetError:
            pass
        return res


class App:
    def __init__(self, base, local, model):
        self.base, self.local, self.model = base, local, model
        self.wd, self.home, self.env, self.cmd = setup(base, local.front.port, model, "low")
        self.idx = 0
        self.events = []
        self.thread = None
        self.debug = os.getenv("DBG") == "1"
        self.errlog = base / "app.err"

    async def boot(self):
        with self.errlog.open("ab") as target:
            self.proc = await asyncio.create_subprocess_exec(
                *self.cmd,
                "app-server",
                "--listen",
                "stdio://",
                env=self.env,
                cwd=self.wd,
                stdin=asyncio.subprocess.PIPE,
                stdout=asyncio.subprocess.PIPE,
                stderr=target,
                limit=16 * 1024 * 1024,
            )
        init = await self.call(
            "initialize",
            {
                "clientInfo": {"name": "qcodex_fixture", "version": "1"},
                "capabilities": {"experimentalApi": True},
            },
        )
        await self.send({"method": "initialized"})
        return init

    async def open(self):
        opts = {
            "cwd": str(self.wd),
            "approvalPolicy": "never",
            "sandbox": "read-only",
            "model": self.model,
            "modelProvider": qc.PROVIDER,
        }
        if self.thread:
            result = await self.call("thread/resume", dict(threadId=self.thread, **opts))
            assert result["thread"]["id"] == self.thread
        else:
            result = await self.call("thread/start", opts)
            self.thread = result["thread"]["id"]
        return result

    async def stop(self):
        if self.proc.returncode is not None:
            return
        self.proc.stdin.close()
        try:
            await asyncio.wait_for(self.proc.wait(), 6)
        except TimeoutError:
            self.proc.terminate()
            await asyncio.wait_for(self.proc.wait(), 3)

    async def send(self, msg):
        self.proc.stdin.write(json.dumps(msg).encode() + b"\n")
        await self.proc.stdin.drain()

    async def receive(self):
        line = await asyncio.wait_for(self.proc.stdout.readline(), 75)
        if not line:
            raise RuntimeError("Fixture exited: " + self.errlog.read_text(errors="replace")[-380:])
        v = json.loads(line)
        if "method" in v and "id" in v:
            raise RuntimeError("Unexpected server request " + str(v.get("method")))
        if self.debug:
            print(
                "rpc", v.get("id"), v.get("method"), v.get("params", {}).get("item", {}).get("type"), flush=True
            )
        if "method" in v:
            self.events.append(v)
        return v

    async def call(self, name, params):
        self.idx += 1
        await self.send({"id": self.idx, "method": name, "params": params})
        while True:
            v = await self.receive()
            if v.get("id") == self.idx:
                if "error" in v:
                    raise RuntimeError((name, str(v["error"])[:250]))
                return v["result"]

    async def start(self, prompt, mode="normal"):
        self.local.response = mode
        result = await self.call(
            "turn/start",
            {
                "threadId": self.thread,
                "model": self.model,
                "effort": "low",
                "input": [{"type": "text", "text": prompt}],
            },
        )
        return result["turn"]["id"]

    async def finish(self, turn=None):
        while True:
            v = await self.receive()
            if v.get("method") != "turn/completed":
                continue
            event = v["params"]["turn"]
            if turn and event["id"] != turn:
                continue
            if self.debug:
                print("DONE", event["status"], str(event.get("error"))[:230])
            return event

    async def ask(self, prompt, mode="normal"):
        return await self.finish(await self.start(prompt, mode))

    def history(self):
        (path,) = (self.home / "sessions").rglob("*" + self.thread + "*.jsonl")
        return [json.loads(s) for s in path.read_text().splitlines()]

    def items(self):
        return [r["payload"] for r in self.history() if r["type"] == "response_item"]

    async def restart(self, model):
        await self.stop()
        self.model = model
        await self.boot()
        return await self.open()
