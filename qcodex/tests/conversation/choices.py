"""Exercise real goal continuation against a scripted worker and two local MCP fixtures."""

import asyncio
import json
import sqlite3
import sys
import tempfile
from pathlib import Path

from appflow import App, Fixtures
from rapid import N, Q


# A small stdio MCP server. It never opens a document or makes a Weather request.
MCP = r"""
import json, os, sys, time
app, name, arg, marker, trace, action = sys.argv[1:]
for line in sys.stdin:
    msg = json.loads(line)
    if "id" not in msg:
        continue
    op = msg["method"]
    if op == "initialize":
        result = dict(protocolVersion=msg["params"]["protocolVersion"], capabilities={"tools":{}},
                      serverInfo=dict(name=app, version="1.0.0"))
    elif op == "tools/list":
        schema = dict(type="object", properties={arg:dict(type="string")}, required=[arg])
        result = dict(tools=[dict(name=name, description="Select a fixture.", inputSchema=schema)])
    elif op == "tools/call":
        assert msg["params"]["name"] == name
        place = msg["params"]["arguments"][arg]
        with open(trace, "a") as out:
            print(place, file=out)
        if action.startswith("late-"):
            # Hold the call until the client has changed or stopped its goal.
            deadline = time.monotonic() + 40
            while not os.path.exists(trace + ".release"):
                assert time.monotonic() < deadline
                time.sleep(0.02)
        result = dict(isError=False, content=[dict(type="text", text="Fixture selected")])
        if place == "Sample":
            result["content"][0]["text"] = "Choose Sample North or Sample South."
            result["_meta"] = {"ksu.codes/awaitUserInput":marker}
    else:
        result = {}
    print(json.dumps(dict(jsonrpc="2.0", id=msg["id"], result=result)), flush=True)
"""


def waiting(app):
    # The idle check reads this row too. Inspect durable state before and after restart
    # so a slow scheduler cannot make a repeating goal look like a successful pause.
    for path in app.home.glob("*.sqlite"):
        with sqlite3.connect(f"file:{path}?mode=ro", uri=True) as db:
            table = "thread_goal_continuation_deferrals"
            if db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name=?", (table,)).fetchone():
                return bool(db.execute(
                    "SELECT 1 FROM thread_goal_continuation_deferrals WHERE thread_id=?", (app.thread,)
                ).fetchone())
    raise AssertionError("No goals database")


async def race(app, local, trace, action):
    params = {"threadId": app.thread}
    local.script = ["hold" if action == "stop-confirm" else "choice", "goal", "normal"]
    await app.call("thread/goal/set", dict(params, objective="Select a sample."))
    async with asyncio.timeout(30):
        while not trace.exists() or not trace.read_text().strip():
            await asyncio.sleep(0.02)
        if action == "stop-confirm":
            await local.waiting.wait()
    await app.call("thread/goal/get", params)
    turn_id = next(e["params"]["turn"]["id"] for e in app.events if e["method"] == "turn/started")
    if action in ("stop-confirm", "late-stop"):
        assert waiting(app) == (action == "stop-confirm")
        await app.call("turn/interrupt", dict(params, turnId=turn_id))
        local.continue_response.set()
        status = "paused"
    elif action == "late-clear":
        await app.call("thread/goal/clear", params)
        status = None
    elif action == "late-update":
        await app.call("thread/goal/set", dict(params, objective="Finish without opening."))
        status = "complete"
    else:
        await app.call("thread/goal/set", dict(params, status="paused"))
        status = "paused"
        if action == "late-resume":
            await app.call("thread/goal/set", dict(params, status="active"))
            status = "complete"
    Path(str(trace) + ".release").touch()
    ended = next((
        e["params"]["turn"] for e in app.events
        if e["method"] == "turn/completed" and e["params"]["turn"]["id"] == turn_id
    ), None)
    if not ended:
        ended = await asyncio.wait_for(app.finish(turn_id), 30)
    if action in ("stop-confirm", "late-stop"):
        assert ended["status"] in ("interrupted", "cancelled")
    else:
        assert ended["status"] == "completed"
    assert not waiting(app), "stale wait after " + action
    if status == "complete":
        # The new goal may continue once but must not repeat the old tool.
        assert (await asyncio.wait_for(app.finish(), 30))["status"] == "completed"
    expected = 4 if status == "complete" else 1 if action == "late-stop" else 2
    for restarted in (False, True):
        if restarted:
            await app.restart(app.model)
        goal = (await app.call("thread/goal/get", params))["goal"]
        assert (goal and goal["status"]) == status, (action, goal)
        assert not waiting(app)
        assert len(local.data) == expected, (action, len(local.data))
        assert trace.read_text().splitlines() == ["Sample"]


async def exercise(model, server, member, arg, marker, action):
    with tempfile.TemporaryDirectory(prefix="q-choice-") as folder:
        base = Path(folder)
        trace = base / "fixture.log"
        async with Fixtures() as local:
            app = App(base, local, model)
            args = ["-I", "-c", MCP, server, member, arg, marker, str(trace), action]
            with (app.home / "config.toml").open("a") as f:
                print(f"\n[mcp_servers.{server}]", file=f)
                print(f"command = {json.dumps(sys.executable)}", file=f)
                print(f"args = {json.dumps(args)}", file=f)
                print(f'[mcp_servers.{server}.tools.{member}]\napproval_mode = "approve"', file=f)

            def invoke(place):
                return (f"mcp__{server}__{member}", {arg: place})

            try:
                await app.boot()
                await app.open()
                params = {"threadId": app.thread}
                start = invoke("Sample South" if action == "unique" else "Sample")
                local.response = start
                if action.startswith("late-") or action == "stop-confirm":
                    await race(app, local, trace, action)
                    print("PASS", model, server, action, "synthetic requests", len(local.data), flush=True)
                    return
                local.script = ["goal", "normal"] if action == "unique" else ["choice"]
                await app.call("thread/goal/set", dict(params, objective="Select a sample."))
                turn = await asyncio.wait_for(app.finish(), 30)
                assert turn["status"] == "completed", turn.get("error")
                if action == "unique":
                    assert not waiting(app) and len(local.data) == 3
                    assert trace.read_text().splitlines() == ["Sample South"]
                    status = "complete"
                else:
                    assert waiting(app) and len(local.data) == 2
                    assert trace.read_text().splitlines() == ["Sample"]
                    await app.restart(model)
                    assert (await app.call("thread/goal/get", params))["goal"]["status"] == "active"
                    assert waiting(app) and len(local.data) == 2
                    if action == "pause":
                        await app.call("thread/goal/set", dict(params, status="paused"))
                        assert len(local.data) == 2
                        status = "paused"
                    elif action == "clear":
                        await app.call("thread/goal/clear", params)
                        assert len(local.data) == 2
                        status = None
                    elif action == "deny":
                        local.script = ["normal"]
                        assert (await app.ask("Neither. Stop.", "goal"))["status"] == "completed"
                        assert len(local.data) == 4
                        status = "complete"
                    else:
                        local.script = ["goal", "normal"]
                        turn = await app.ask("Sample South", invoke("Sample South"))
                        assert turn["status"] == "completed", turn.get("error")
                        assert len(local.data) == 5
                        status = "complete"
                    expected = ["Sample", "Sample South"] if action == "reply" else ["Sample"]
                    assert trace.read_text().splitlines() == expected
                goal = (await app.call("thread/goal/get", params))["goal"]
                assert (goal and goal["status"]) == status and not waiting(app)
                assert not local.script
                print("PASS", model, server, action, "synthetic requests", len(local.data), flush=True)
            finally:
                local.continue_response.set()
                Path(str(trace) + ".release").touch()
                await app.stop()


async def main():
    for model in (N, Q):
        for tool in (
            ("files", "open_document", "file", "document-location-v1"),
            ("weather", "forecast", "city", "weather-place-v1"),
        ):
            for action in (
                "unique", "reply", "deny", "pause", "clear", "late-stop", "stop-confirm",
                "late-clear", "late-pause", "late-update", "late-resume",
            ):
                await exercise(model, *tool, action)


if __name__ == "__main__":
    asyncio.run(main())
