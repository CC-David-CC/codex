"""One read-only Qcodex turn over stdio for the Workflows host.

The host must journal the thread ID before allowing the paid turn to start.
A read request can only inspect an existing turn, never start another.
"""

import asyncio
import json
import os
import sys
from contextlib import contextmanager
from pathlib import Path
from uuid import UUID

import fleet_rpc as rpc


def identifier(value):
    return str(UUID(value))


def send(event, **values):
    print(json.dumps(dict(event=event, **values)), flush=True)


class FailedTurn(RuntimeError):
    """A terminal failure may still have a settled usage receipt."""

    def __init__(self, message, code="turn_failed"):
        super().__init__(message)
        self.code = code


def server_args(q, model, limit=None):
    # A short-lived helper has no plugin tools. Starting the marketplace
    # sync here can leave another interrupted clone after each fork.
    output = [] if limit is None else ["--output-tokens", str(limit)]
    return [
        str(q.ROOT / "qcodex.py"),
        "-m",
        model,
        *output,
        "-c",
        "features.plugins=false",
    ]


def read_reply(row, thread, turn):
    if row["id"] != thread:
        raise RuntimeError("Wrong conversation returned")
    matches = [item for item in row["turns"] if item["id"] == turn]
    if len(matches) == 1 and matches[0]["status"] in ("failed", "interrupted"):
        error = matches[0].get("error") or {}
        if "status 503" in str(error.get("message", "")):
            raise FailedTurn("The worker is unavailable", "worker_unavailable")
        raise FailedTurn("Turn ended without a final answer")
    if len(matches) != 1 or matches[0]["status"] != "completed":
        raise RuntimeError("Turn has no completed record")
    messages = [
        item["text"]
        for item in matches[0]["items"]
        if item["type"] == "agentMessage"
        and item.get("phase") in (None, "final_answer")
    ]
    if not messages:
        raise FailedTurn("Turn has no completed answer")
    return messages[-1]


async def export(q, req):
    """Host-only action for the latest completed answer of the active local thread."""
    if os.environ.get("QCODEX_FLEET_REMOTE"):
        raise ValueError("Select a local Qcodex thread to save an answer")
    thread = identifier(req["thread"])
    model = req["model"]
    if not isinstance(model, str) or not model or model.startswith("-"):
        raise ValueError("Missing model")
    async with rpc.session(Path.cwd(), server_args(q, model)) as client:
        row = await rpc.read_thread(client, thread)
        if not row["turns"]:
            raise RuntimeError("No turns available")
        turn = identifier(row["turns"][-1]["id"])
        answer = read_reply(row, thread, turn)
    if req["action"] == "anchor":
        send("anchor", thread=thread, turn=turn)
    else:
        send("answer", thread=thread, turn=turn, text=answer)


@contextmanager
def branch_environment(q, request, model):
    """Only the isolated app server for this single turn receives these controls."""
    enabled = request.get("tools", False)
    count = request.get("max_requests", 1)
    if (
        type(enabled) is not bool
        or type(count) is not int
        or count < 1
        or (not enabled and count != 1)
    ):
        raise ValueError("Invalid workflow request limit")
    access = "read" if enabled else "text"
    overrides = {
        "QCODEX_PCC_ACCESS": access,
        "QCODEX_PCC_REQUESTS": str(count),
        "QCODEX_PCC_FROM_TURN": None,
    }
    parent = request.get("parent")
    source = "base"
    if parent:
        thread, turn = identifier(parent["thread"]), identifier(parent["turn"])
        path = q.codex_home() / "pcc-prefix-v1" / f"{thread}.{turn}.json"
        source = "legacy"
        if path.is_file():
            schema = json.loads(path.read_bytes())
            if schema["model"] != model or not isinstance(schema["tools"], list):
                raise RuntimeError("Parent model or tool manifest changed")
            overrides["QCODEX_PCC_FROM_TURN"] = turn
            source = "inherited"
    old = {k: os.environ.get(k) for k in overrides}

    def apply(values):
        for key, value in values.items():
            if value is None:
                os.environ.pop(key, None)
            else:
                os.environ[key] = value

    try:
        apply(overrides)
        yield access, source
    finally:
        apply(old)


def tool_event(item):
    kind = item["type"]
    if kind not in (
        "commandExecution",
        "fileRead",
        "readFile",
        "viewImage",
        "imageView",
        "dynamicToolCall",
        "mcpToolCall",
        "toolCall",
    ):
        return None
    # Never put a shell command, raw path or output in a usage receipt.
    return {"type": kind, "status": item.get("status", "completed")}


async def exchange(q, model, request):
    folder = Path.cwd()
    limit = request["max_tokens"]
    if type(limit) is not int or not 1 <= limit <= 16384:
        raise ValueError("Expected a positive turn allowance")
    argv = server_args(q, model, limit)
    with branch_environment(q, request, model) as (access, source):
        await run_turn(q, model, request, argv, folder, limit, access, source)


async def run_turn(q, model, request, argv, folder, limit, access, source):
    events = []
    failed = None

    def completed(item):
        if data := tool_event(item):
            events.append(data)

    async with rpc.session(folder, argv) as client:
        if request["action"] == "read":
            thread, turn = identifier(request["thread"]), identifier(request["turn"])
            try:
                row = await rpc.read_thread(client, thread)
                for step in row["turns"]:
                    if step["id"] == turn:
                        for item in step["items"]:
                            completed(item)
                answer = read_reply(row, thread, turn)
            except FailedTurn as exc:
                answer = None
                failed = exc.code
        else:
            parent = request.get("parent")
            if parent:
                thread = await rpc.branch(
                    client,
                    folder,
                    model,
                    identifier(parent["thread"]),
                    identifier(parent["turn"]),
                    workflow_access=access,
                )
            else:
                setup = await client.request(
                    "thread/start",
                    {
                        "cwd": str(folder),
                        "model": model,
                        "modelProvider": q.PROVIDER,
                        "sandbox": "read-only",
                        "approvalPolicy": "never",
                        "config": {
                            "features.multi_agent": False,
                            "features.apps": False,
                            "features.shell_tool": True,
                            "web_search": "disabled",
                        },
                    },
                )
                if (
                    setup["modelProvider"] != q.PROVIDER
                    or setup["model"] != model
                    or setup["sandbox"]["type"] != "readOnly"
                    or setup["approvalPolicy"] != "never"
                    or Path(setup["cwd"]).resolve() != folder
                ):
                    raise RuntimeError(
                        "Unexpected provider, model, directory or permissions"
                    )
                thread = identifier(setup["thread"]["id"])
            # The host supplies only local paths it has already validated and staged.
            images = [
                str(Path(path).resolve(strict=True))
                for path in request.get("images", [])
            ]
            send("ready", thread=thread, model=model, access=access, prefix=source)
            if sys.stdin.readline(128).strip() != thread:
                raise RuntimeError("No durable dispatch acknowledgement")
            turn = None

            def started(value):
                nonlocal turn
                turn = identifier(value)
                send("started", thread=thread, turn=turn)

            try:
                turn, answer = await rpc.run(
                    client,
                    thread,
                    request["prompt"],
                    started,
                    images=images,
                    on_item=completed,
                )
            except RuntimeError:
                if not turn:
                    raise
                try:
                    answer = read_reply(
                        await rpc.read_thread(client, thread), thread, turn
                    )
                except FailedTurn as exc:
                    answer = None
                    failed = exc.code
    receipt = q.turn_usage(thread, turn, True)
    if (
        receipt["workers"] != [model]
        or receipt["pending"]
        or not receipt["requests"]
        or (not failed and receipt["completed"] != receipt["requests"])
    ):
        raise RuntimeError("The matching turn has no settled receipt")
    fields = (
        "thread",
        "turn",
        "workers",
        "requests",
        "completed",
        "pending",
        "evaluated",
        "resident",
        "host_ram",
        "local_disk",
        "accepted",
        "cc",
    )
    if failed == "turn_failed" and receipt["completed"] == receipt["requests"]:
        if events and receipt["requests"] >= request.get("max_requests", 1):
            failed = "request_limit"
        elif receipt["accepted"] >= limit * receipt["requests"]:
            failed = "output_limit"
    send(
        "complete",
        text=answer,
        failed=failed,
        tools=events,
        usage={key: receipt[key] for key in fields},
    )


def main(q):
    req = json.loads(sys.stdin.readline(2**20))
    if req["action"] in ("export", "anchor"):
        asyncio.run(export(q, req))
        return 0
    if req["action"] not in ("info", "run", "read"):
        raise ValueError("Unknown workflow operation")
    registry = q.load_registry(q.discovery(q.read_key_file(q.key_path())))
    selected = q.resolve_model(
        req.get("model") or q.load_settings(registry)["default_model"], registry
    )
    model = next(
        m for m in q.enabled_models(registry["models"], selected) if m["id"] == selected
    )
    group = model["worker_group"]
    if group.get("native_forks") is not True or group.get("turn_usage") is not True:
        raise RuntimeError("Choose a worker with native forks and turn receipts")
    if req["action"] == "info":
        send(
            "info",
            model=selected,
            image_policy=group.get("image_policy"),
            context_tokens=model["context_window"],
            prefix_reuse=group.get("prefix_reuse", False),
        )
    else:
        asyncio.run(exchange(q, selected, req))
    return 0
