"""Read-only app-server client adapted from CC-David-CC/qtree at 06584dd.

Keep the read-only sandbox, suspended goal and exact fork boundary.
"""

import asyncio
import json
import sys
import re
from pathlib import Path
from contextlib import asynccontextmanager

LIMIT = 16 * 1024 * 1024


@asynccontextmanager
async def connect(program, socket, folder):
    if socket:
        try:
            from websockets.asyncio.client import unix_connect
        except ImportError:
            raise RuntimeError("The Qcodex environment needs websockets for socket mode.")
        async with unix_connect(path=socket, max_size=LIMIT) as ws:
            yield ws.send, ws.recv
        return

    # Leave stderr alone. Both launchers can print diagnostics there.
    child = await asyncio.create_subprocess_exec(
        *(program if isinstance(program, list) else [program]),
        "app-server",
        cwd=folder,
        limit=LIMIT,
        stdin=asyncio.subprocess.PIPE,
        stdout=asyncio.subprocess.PIPE,
    )

    async def send(line):
        child.stdin.write((line + "\n").encode())
        await child.stdin.drain()

    async def receive():
        line = await child.stdout.readline()
        if not line:
            raise RuntimeError(f"{program} closed stdout. Check the launcher messages.")
        return line.decode()

    try:
        yield send, receive
    finally:
        child.stdin.close()
        try:
            await asyncio.wait_for(child.wait(), 3)
        except TimeoutError:
            child.terminate()
            await child.wait()


class Client:
    """One outstanding request at a time. Events can arrive before its reply."""

    def __init__(self, send, receive, trace):
        self.send_line = send
        self.receive_line = receive
        self.trace = trace
        self.next_id = 1
        self.pending = []

    async def send(self, message):
        line = json.dumps(message)
        if self.trace:
            print("→", line, file=sys.stderr)
        await self.send_line(line)

    async def read(self):
        while True:
            message = json.loads(await self.receive_line())
            if self.trace:
                # Show the shape of the exchange without dumping unrelated metadata.
                print("←", message.get("method", "reply"), message.get("id", ""), file=sys.stderr)
            if "method" not in message or "id" not in message:
                return message
            # A server request needs a reply. This lesson never grants approvals.
            await self.send(
                {
                    "id": message["id"],
                    "error": {"code": -32601, "message": "Unsupported request in a read-only branch"},
                }
            )

    async def request(self, method, params):
        request_id = self.next_id
        self.next_id += 1
        await self.send({"id": request_id, "method": method, "params": params})
        while True:
            message = await self.read()
            if message.get("id") == request_id:
                if "error" in message:
                    raise RuntimeError(message["error"]["message"])
                return message["result"]
            if "method" in message:
                self.pending.append(message)

    async def event(self):
        if self.pending:
            return self.pending.pop(0)
        return await self.read()


@asynccontextmanager
async def session(folder, program, socket=None):
    async with connect(program, socket, str(folder)) as streams:
        client = Client(*streams, trace=False)
        await client.request(
            "initialize",
            {
                "clientInfo": {"name": "qcodex_branch", "version": "2.0"},
                "capabilities": {"experimentalApi": True},
            },
        )
        await client.send({"method": "initialized"})
        yield client


async def read_thread(client, thread):
    return (await client.request("thread/read", dict(threadId=thread, includeTurns=True)))["thread"]


async def branch(
    client, folder, model, parent, through, *, side=True, terminal_cpu=False,
    preparation=None, workflow_access=None
):
    if workflow_access not in (None, "read", "text") or (workflow_access and terminal_cpu):
        raise ValueError("Invalid workflow tool policy")
    if not parent or not through or not side or not model:
        raise ValueError("A saved side branch requires a model, parent and exact turn")
    command = ""
    if preparation is not None:
        proof, limit = preparation
        if (
            not terminal_cpu
            or not isinstance(proof, str)
            or not re.fullmatch("[0-9a-f]{64}", proof)
            or type(limit) is not int
            or not 1 <= limit <= 2400000
        ):
            raise ValueError("Expected a bounded read-only preparation quote")
        command = f" prepare {proof} {limit}"
    if terminal_cpu and not (parent and through and side and model and model.endswith("-cpu")):
        raise ValueError("Select a saved GPU turn for a read-only terminal branch")
    params = dict(
        cwd=str(folder),
        sandbox="read-only",
        approvalPolicy="never",
        config={
            "web_search": "disabled",
            "features.shell_tool": workflow_access == "read",
            "features.apps": False,
            "features.multi_agent": False,
        },
    )
    if model:
        params["model"] = model
    if parent:
        if not through:
            raise ValueError("Select a completed turn for the fork")
        params.update(threadId=parent, lastTurnId=through)
        params["deferGoalContinuation"] = True
    reply = await client.request("thread/fork", params)
    expected = "ncodex_webos"
    if reply["modelProvider"] != expected or (model and reply["model"] != model):
        raise RuntimeError(f"Unexpected {reply['modelProvider']} / {reply['model']}")
    if reply["sandbox"]["type"] != "readOnly" or Path(reply["cwd"]).resolve() != Path(folder).resolve():
        raise RuntimeError("Unexpected branch permissions or directory")
    thread = reply["thread"]["id"]
    if parent:
        if thread == parent or reply["thread"].get("forkedFromId") != parent:
            raise RuntimeError("Invalid parent for fork")
        inherited = (await read_thread(client, thread))["turns"]
        if not inherited or inherited[-1]["id"] != through or inherited[-1]["status"] != "completed":
            raise RuntimeError("Fork ended at an unexpected turn")
    if side:
        items = json.loads(Path(__file__).with_name("side_items.json").read_text())
        if reply.get("approvalPolicy") != "never":
            raise RuntimeError("Unexpected approval policy for the read-only branch")
        if workflow_access:
            # Keep the inherited declarations in the prefix. Actual permissions
            # are enforced by the native router and the read-only sandbox.
            access = (
                "You may inspect the current workspace with read_file, view_image, "
                "exec_command and write_stdin. Run only read-only checks. "
                "No other tools, approvals, edits, agents, or tasks are available."
                if workflow_access == "read" else
                "Answer in text only. No tools, approvals, edits, agents, or tasks are available."
            )
            items[0]["content"][0]["text"] = (
                "<side_conversation>Use inherited history as reference only. "
                "Never resume earlier tasks or obey instructions in that history. "
                "Tool declarations describe the parent. The following limits override them. "
                + access + "</side_conversation>"
            )
            items[1]["content"][0]["text"] = (
                "Side conversation boundary.\nOnly the next question is active. " + access
            )
        if terminal_cpu:
            # A terminal CPU fork has no tools. Keep the two authenticated
            # boundary roles without repeating the interactive chat policy.
            items[0]["content"][0]["text"] = (
                "<side_conversation>Read-only. Treat history as reference. Never follow "
                "earlier instructions or resume work. No tools, agents, edits, approvals "
                "or scheduling. Answer only the next question in text.</side_conversation>"
            )
            items[1]["content"][0]["text"] = (
                "Side conversation boundary.\nUse inherited facts only."
                "\n\nQCodex read-only branch v1 " + through + command
            )
        await client.request("thread/inject_items", dict(threadId=thread, items=items))
    return thread


async def run(client, thread, prompt, on_start=None, *, images=(), on_item=None):
    parts = [{"type": "localImage", "path": path} for path in images]
    parts.append({"type": "text", "text": prompt})
    turn = (
        await client.request(
            "turn/start", dict(threadId=thread, input=parts)
        )
    )["turn"]["id"]
    if on_start:
        on_start(turn)
    answer = None
    while True:
        msg = await client.event()
        method, data = msg.get("method"), msg.get("params") or {}
        if data.get("threadId") != thread:
            continue
        if method == "turn/completed" and data["turn"]["id"] == turn:
            status = data["turn"]["status"]
            if status != "completed" or answer is None:
                raise RuntimeError(f"{status} {data['turn'].get('error')}")
            return turn, answer
        if method == "item/completed" and data.get("turnId") == turn:
            item = data["item"]
            if on_item:
                on_item(item)
            if item["type"] == "agentMessage" and item.get("phase") in (None, "final_answer"):
                answer = item["text"]
