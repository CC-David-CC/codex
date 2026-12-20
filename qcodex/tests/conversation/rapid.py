"""Type five follow-ups into an isolated native TUI with a local synthetic worker."""

import asyncio
import json
import os
import shlex
import subprocess as sp
import sys
import tempfile
from pathlib import Path
from uuid import uuid4

import bridge
from aiohttp import web
from aiohttp.test_utils import TestServer
from webos_inference import chat_tools as ct

import qcodex as qc

Q = "qwen4-llm-49-gpu"
N = "nemochonk-llm-60-gpu"
LINES = [
    "hey",
    "whats up",
    "how are you?",
    "got an update on what we were working on?",
    "also do we have any place to be today?",
]


def tool(i, name, args):
    return {
        "type": "function",
        "index": i,
        "id": "c" + str(i),
        "function": {"name": name, "arguments": json.dumps(args)},
    }


def validate(data):
    """Validate the actual serialized chat request before delivering any fixtures."""
    model = data["model"]
    if model not in {Q, N}:
        raise web.HTTPBadRequest(reason="Unknown fixture model")
    try:
        ct.tool_options(data)
        ct.normalize_messages(data["messages"], True, model)
    except ct.InferenceError as err:
        raise web.HTTPBadRequest(
            text=json.dumps({"error": {"message": str(err)}}), content_type="application/json"
        ) from err
    if model == N and data.get("reasoning_effort", "high") not in ("low", "high", "xhigh", "max"):
        raise web.HTTPBadRequest(reason="NemoChonk supports low, high or max.")
    return model


async def send_title(request, ident, model, reply):
    response = web.StreamResponse(headers={"Content-Type": "text/event-stream"})
    await response.prepare(request)
    for delta in [{"role": "assistant"}, {"content": json.dumps(reply)}, {}]:
        frame = {
            "model": model,
            "id": ident,
            "object": "chat.completion.chunk",
            "created": 1,
            "choices": [{"index": 0, "delta": delta, "finish_reason": None if delta else "stop"}],
        }
        if not delta:
            frame["usage"] = {"prompt_tokens": 23, "completion_tokens": 7, "total_tokens": 30}
        await response.write(b"data: " + json.dumps(frame).encode() + b"\n\n")
    await response.write(b"data: [DONE]\n\n")
    return response


class Local:
    def __init__(self):
        self.state = []
        self.incoming = []
        self.streams = []
        self.title_after = []
        self.title_attempts = []
        self.refusals = []

    async def models(self, request):
        formats = ["json_schema"] if os.getenv("QDIRECTTITLE") else []
        capabilities = {"slots": 1, "processor": "gpu", "structured_output": formats}
        return web.json_response(
            {
                "data": [
                    {"id": Q, "webos": capabilities},
                    {"id": N, "webos": {**capabilities, "reasoning_efforts": ["low", "high", "max"]}},
                ]
            }
        )

    async def complete(self, request):
        data = await request.json()
        self.incoming.append(data)
        model = validate(data)
        ident = "chatcmpl-" + str(uuid4())
        text = "Synthetic reply " + str(len(self.incoming))
        title = any(t["function"]["name"] == "structured_response" for t in data.get("tools", []))
        fmt = data.get("response_format", {})
        direct = fmt.get("json_schema", {}).get("schema", {})
        if title or direct:
            if os.getenv("QDIRECTTITLE"):
                assert not title and fmt.get("type") == "json_schema"
                assert fmt["json_schema"]["strict"] is True
                assert direct == {
                    "type": "object",
                    "required": ["title"],
                    "additionalProperties": False,
                    "properties": {"title": {"type": "string", "minLength": 1, "maxLength": 35}},
                }
                assert not {"tools", "tool_choice", "parallel_tool_calls"}.intersection(data)
                assert data.get("reasoning_effort") == ("off" if model == Q else "low")
                instruction, message = data["messages"]
                assert instruction["role"] in ("system", "developer")
                assert "title" in str(instruction["content"]) and "read_file" not in str(instruction["content"])
                assert message["role"] == "user"
                assert message["content"] in (LINES[0], [{"type": "text", "text": LINES[0]}])
            self.title_attempts.append((request.headers.get("Idempotency-Key"), data))
            if len(self.title_attempts) <= int(os.getenv("QNAMEBUSY", "0")):
                return web.json_response(
                    {"error": {"message": "Other session using worker", "code": "tier_busy"}},
                    status=429,
                    headers={"Retry-After": "1"},
                )
            self.title_after.append((len(self.state), len(self.streams)))
            reply = {"title": "Check a sample"}
            if direct:
                return await send_title(request, ident, model, reply)
            if "summary" in data["tools"][-1]["function"]["parameters"].get("properties", {}):
                reply = {"summary": "Checked fixture", "next_action": None}
            msg = {"role": "assistant", "content": None, "tool_calls": [tool(0, "structured_response", reply)]}
            return web.json_response(
                {
                    "model": model,
                    "id": ident,
                    "object": "chat.completion",
                    "created": 1,
                    "choices": [{"index": 0, "message": msg, "finish_reason": "tool_calls"}],
                    "usage": {"prompt_tokens": 23, "completion_tokens": 7, "total_tokens": 30},
                }
            )
        if os.environ.get("QBUSY") and not self.refusals:
            self.refusals.append((request.headers.get("Idempotency-Key"), data))
            return web.json_response(
                {"error": {"message": "Synthetic busy", "code": "tier_busy", "type": "tier_busy"}},
                status=429,
                headers={"Retry-After": "1"},
            )
        if self.refusals and not self.state:
            assert self.refusals[0][0] and self.refusals[0] == (request.headers.get("Idempotency-Key"), data)
        self.state.append(data)
        finish = "stop"
        idx = len(self.state)
        chunks = [{"role": "assistant"}, {"reasoning_content": "Fixture notes."}, {"content": text}]
        if os.environ.get("QTOOL") and idx == 1:
            assert "exec_command" in [t["function"]["name"] for t in data["tools"]]
            chunks[-1] = {"tool_calls": [tool(0, "exec_command", {"cmd": "printf 'MARK0\\000END0'"})]}
            finish = "tool_calls"
        if not data.get("stream"):
            return web.json_response(
                {
                    "model": model,
                    "id": ident,
                    "object": "chat.completion",
                    "created": 1,
                    "choices": [
                        {"index": 0, "message": {"role": "assistant", "content": text}, "finish_reason": finish}
                    ],
                    "usage": {"prompt_tokens": 23, "completion_tokens": 7, "total_tokens": 30},
                }
            )
        res = web.StreamResponse(headers={"Content-Type": "text/event-stream"})
        await res.prepare(request)
        try:
            for i, delta in enumerate(chunks + [{}]):
                if i == 2:
                    await asyncio.sleep(float(os.getenv("QWAIT", "3.65")) if idx == 1 else 0.2)
                block = {
                    "model": model,
                    "id": ident,
                    "object": "chat.completion.chunk",
                    "created": 1,
                    "choices": [
                        {"index": 0, "delta": delta, "finish_reason": finish if i == len(chunks) else None}
                    ],
                }
                await res.write(b"data: " + json.dumps(block).encode() + b"\n\n")
            await res.write(b"data: [DONE]\n\n")
            self.streams.append("done")
        except ConnectionResetError:
            self.streams.append("cancel")
        return res

    async def __aenter__(self):
        app = web.Application()
        app.router.add_get("/v1/models", self.models)
        app.router.add_post("/v1/chat/completions", self.complete)
        self.worker = TestServer(app)
        await self.worker.start_server()
        front = bridge.application(str(self.worker.make_url("/v1")))
        self.wire = []
        self.wait_seconds = []

        @web.middleware
        async def trace(request, handler):
            body = await request.json()
            self.wait_seconds.append(int(request.headers.get("X-Qcodex-Wait-Seconds", 0)))
            f = body.get("text", {}).get("format", {}).get("schema", {}).get("properties", {})
            self.wire.append(
                (body.get("model"), body.get("reasoning", {}).get("effort"), list(f), len(body["input"]))
            )
            response = await handler(request)
            if response.status >= 400 and response.status != 429:
                print("status", response.status)
            return response

        front.middlewares.insert(0, trace)
        self.front = TestServer(front)
        await self.front.start_server()
        return self

    async def __aexit__(self, *exc):
        await self.front.close()
        await self.worker.close()


def setup(base, port, model, effort):
    wd = base / "work"
    wd.mkdir(exist_ok=True)
    home = base / "home"
    home.mkdir(exist_ok=True)
    codex = home / "codex"
    codex.mkdir(exist_ok=True)
    conf = codex / "config.toml"
    if not conf.exists():
        conf.write_text(
            "check_for_update_on_startup = false\n[analytics]\nenabled = false\n[projects."
            + json.dumps(str(wd))
            + ']\ntrust_level = "trusted"\n'
        )
    reg = qc.load_registry()
    entries = [m for m in qc.resolved_models(reg) if m["id"] in (Q, N)]
    catalog = base / "catalog.json"
    catalog.write_text(json.dumps(qc.catalog_payload(entries)))
    binary = os.path.realpath(os.environ["QFIX_BIN"])
    cmd = qc.codex_command(
        binary, port, catalog, model, ["-c", "model_reasoning_effort=" + json.dumps(effort)], 15
    )
    cmd.extend(["-c", "features.plugins=false"])
    env = {
        "GIT_ALLOW_PROTOCOL": "file",
        "GIT_TERMINAL_PROMPT": "0",
        "HOME": str(home),
        "CODEX_HOME": str(codex),
        "PATH": "/usr/local/bin:/usr/bin:/bin",
        "LANG": "C.UTF-8",
        "TERM": "xterm-256color",
        "QCODEX_LOCAL_TOKEN": "local-fixture",
        "NO_PROXY": "127.0.0.1,localhost",
        "QCODEX_LAUNCHER": "qcodex",
        "USER": "tester",
        "TMPDIR": str(base),
    }
    return wd, codex, env, cmd


def delivered(body):
    return [
        line
        for msg in body["messages"]
        if msg.get("role") == "user"
        for part in (msg["content"] if isinstance(msg["content"], list) else [{"text": msg["content"]}])
        for line in part.get("text", "").splitlines()
        if line in LINES
    ]


def parse(codex):
    names = []
    output = []
    counts = {}
    for p in (codex / "sessions").rglob("*.jsonl"):
        # Only complete JSONL records count while the subprocess is writing.
        for row in p.read_bytes().split(b"\n")[:-1]:
            item = json.loads(row)
            v = item["payload"]
            key = item["type"] + "." + str(v.get("type", ""))
            counts[key] = counts.get(key, 0) + 1
            if item["type"] == "response_item":
                if v.get("role") == "user":
                    names.extend(
                        line
                        for c in v.get("content", [])
                        for line in c.get("text", "").splitlines()
                        if line in LINES
                    )
                output.append((v.get("type"), v.get("role")))
    return names, output, counts


async def tty(model, effort, debug=False):
    with tempfile.TemporaryDirectory(prefix="q-burst-") as d:
        base = Path(d)
        async with Local() as local:
            wd, home, env, cmd = setup(base, local.front.port, model, effort)
            tmux = ["/usr/bin/tmux", "-S", str(base / "tty.sock"), "-f", "/dev/null"]

            def run(*args, fail=True):
                result = sp.run([*tmux, *args], check=False, cwd=wd, capture_output=True, timeout=6, env=env)
                if fail and result.returncode:
                    raise RuntimeError(result.stderr.decode()[:130])
                return result.stdout.decode(errors="replace")

            def view():
                return run("capture-pane", "-pt", "probe", "-S", "-60").strip()

            async def enter(line):
                delay = float(os.getenv("QKEY", ".021"))
                if delay > 0:
                    batches = list(line)
                    # Scheduling delays can deliver the last few characters together.
                    if line == LINES[-1] and os.getenv("QRUNS"):
                        sizes = [int(n) for n in os.environ["QRUNS"].split(",")]
                        assert sizes and min(sizes) >= 2
                        pos = len(line) - sum(sizes)
                        assert pos > 0
                        batches = batches[:pos]
                        for size in sizes:
                            batches.append(line[pos : pos + size])
                            pos += size
                    elif os.getenv("QSUFFIX"):
                        size = LINES.index(line) + 1
                        batches = [*line[:-size], line[-size:]]
                    for index, c in enumerate(batches):
                        if len(c) > 1:
                            await asyncio.sleep(float(os.getenv("QPAUSE", "0")))
                        if os.getenv("QENTER") and index == len(batches) - 1:
                            # Send printable bytes literally. tmux treats "up" as the arrow key.
                            run(
                                "send-keys",
                                "-t",
                                "probe",
                                "-l",
                                "--",
                                c,
                                ";",
                                "send-keys",
                                "-t",
                                "probe",
                                "Enter",
                            )
                            return
                        run("send-keys", "-t", "probe", "-l", "--", c)
                        await asyncio.sleep(delay)
                else:
                    run("send-keys", "-t", "probe", "-l", "--", line)
                await asyncio.sleep(float(os.getenv("QRETURN", ".050")))
                run("send-keys", "-t", "probe", "Enter")

            run(
                "new-session",
                "-d",
                "-s",
                "probe",
                "-x",
                "122",
                "-y",
                "40",
                "exec " + shlex.join([*cmd, "--no-alt-screen", "--sandbox", "read-only", "-a", "never"]),
            )
            try:
                for i in range(100):
                    await asyncio.sleep(0.078)
                    s = view()
                    if model in s and str(wd) in s and "loading" not in s:
                        await asyncio.sleep(0.21)
                        break
                    if "trust" in s.lower() and "press enter" in s.lower():
                        run("send-keys", "-t", "probe", "Enter")
                else:
                    raise RuntimeError("TUI did not become ready")
                if debug:
                    print("BEFORE", s[-550:])
                times = [float(x) for x in os.getenv("QGAPS", "0.018,0.095,0.35,0.68,0.15").split(",")]
                for line, delay in zip(LINES, times, strict=True):
                    await enter(line)
                    await asyncio.sleep(delay)
                ntools = int(bool(os.getenv("QTOOL")))
                for i in range(int(os.getenv("QTICKS", "152"))):
                    await asyncio.sleep(0.09)
                    s = view()
                    msgs, items, counts = parse(home)
                    if (
                        i >= 4
                        and msgs == LINES
                        and local.title_after
                        and local.state
                        and delivered(local.state[-1]) == LINES
                        and counts.get("event_msg.task_complete", 0) == len(local.state) - ntools > 0
                        and len(local.streams) == len(local.state)
                        and "Synthetic reply" in s
                        and "esc to interrupt" not in s.lower()
                    ):
                        break
                if debug:
                    print("AFTER", s[-1350:])
                    print("HISTORY", items[-15:], counts)
                sent = [delivered(m) for m in local.state]
                actual = [d.get("reasoning_effort") for d in local.state]
                expected = {"none": "off", "provider": None}.get(effort, effort)
                ordered = (
                    bool(sent) and all(LINES[: len(lines)] == lines for lines in sent) and sent[-1] == LINES
                )
                ok = (
                    msgs == LINES
                    and ordered
                    and "Synthetic reply" in s
                    and "esc to interrupt" not in s.lower()
                    and all(d.get("model") == model for d in local.state)
                    and all(m == expected for m in actual)
                    and "cancel" not in local.streams
                    and len(local.state) == len(local.streams)
                )
                replies = counts.get("event_msg.task_complete", 0)
                title_modes = [a[1] for a in local.wire if "title" in a[2]]
                title_count = 1 + int(os.getenv("QNAMEBUSY", "0"))
                ok = (
                    ok
                    and title_modes == ["none" if model == Q else "low"] * title_count
                    and len(local.title_attempts) == title_count
                    and bool(local.title_attempts[0][0])
                    and all(item == local.title_attempts[0] for item in local.title_attempts)
                )
                ok = (
                    ok
                    and len(local.title_after) == 1
                    and local.title_after[0][0] == local.title_after[0][1] > 0
                )
                if os.getenv("QAFTER"):
                    ok = ok and local.title_after == [(len(local.state), len(local.state))]
                ok = (
                    ok
                    and replies == len(local.state) - ntools
                    and len(local.refusals) == int(bool(os.getenv("QBUSY")))
                )
                if ntools:
                    ok = (
                        ok
                        and len(sent) > 1
                        and sent[1] == sent[0]
                        and len(sent[0]) < len(LINES)
                        and counts.get("response_item.function_call_output") == 1
                        and any(
                            i.get("role") == "tool" and r"MARK0\x00END0" in i["content"]
                            for i in local.state[1]["messages"]
                        )
                    )
                print(
                    "BURST",
                    model,
                    effort,
                    "passed",
                    ok,
                    "requests",
                    len(sent),
                    "delivered",
                    len(sent[-1]) if sent else 0,
                    "saved",
                    len(msgs),
                    "task_complete",
                    replies,
                    "streams",
                    len(local.streams),
                    "modes",
                    set(actual),
                    "titles",
                    [a[1] for a in local.wire if a[2]],
                    "after",
                    local.title_after,
                    flush=True,
                )
                if debug or not ok:
                    print("detail", local.wire, sent, msgs, flush=True)
                    if local.state:
                        last = local.state[-1]["messages"]
                        print(
                            "PROMPTS",
                            [
                                m.get("content")
                                for m in last
                                if m.get("role") == "user" and len(str(m.get("content"))) < 230
                            ],
                            flush=True,
                        )
                    print("COMPOSE", s[-460:], flush=True)
                return ok
            finally:
                run("send-keys", "-t", "probe", "C-c", "C-c", fail=False)
                await asyncio.sleep(0.28)
                run("kill-server", fail=False)


async def main():
    if len(sys.argv) > 1 and sys.argv[1] == "all":
        modes = [
            (m["id"], v["effort"])
            for m in qc.resolved_models(qc.load_registry())
            if m["id"] in (Q, N)
            for v in qc.thinking.selectors(m)
        ]
        assert len(modes) == 9
        checks = []
        width = int(os.getenv("QPARALLEL", "2"))
        for i in range(0, len(modes), width):
            checks.extend(await asyncio.gather(*(tty(m, e) for m, e in modes[i : i + width])))
        print("TOTAL", sum(checks), len(modes), flush=True)
        assert len(checks) == len(modes) and all(checks)
    else:
        assert await tty(
            sys.argv[1] if len(sys.argv) > 1 else Q, sys.argv[2] if len(sys.argv) > 2 else "high", debug=True
        )


if __name__ == "__main__":
    asyncio.run(main())
