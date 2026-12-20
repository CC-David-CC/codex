"""Start and complete an actual app-server goal using a local Chat Completions fixture."""

import asyncio
import os
import tempfile
from pathlib import Path
from unittest.mock import patch

import bridge
from appflow import App, Fixtures
from rapid import N, Q


async def restart(app, model):
    if os.getenv("QUPGRADE"):
        app.cmd[0] = os.path.realpath(os.environ["QUPGRADE"])
    await app.restart(model)


async def exercise(model, alternate, *, fresh=False):
    with tempfile.TemporaryDirectory(prefix="q-goal-") as directory:
        async with Fixtures() as local:
            app = App(Path(directory), local, model)
            try:
                await app.boot()
                await app.open()
                if not fresh:
                    assert (await app.ask("Start a synthetic task."))["status"] == "completed"
                before = len(local.data)
                objective = "Read sample GOLD37 and finish the goal."
                local.response = "goal"
                args = {"threadId": app.thread}
                result = await app.call("thread/goal/set", {**args, "objective": objective})
                assert result["goal"]["status"] == "active"
                turn = await asyncio.wait_for(app.finish(), 35)
                assert turn["status"] == "completed", turn.get("error")
                assert len(local.data) == before + 2, "unexpected repeat or missing follow-up"
                goal_messages = local.data[before][-1]["messages"]
                context = [m for m in goal_messages if objective in str(m.get("content"))]
                assert len(context) == 1 and context[0]["role"] == "user"
                assert tag("goal_objective", objective) in str(context[0]["content"])
                assert not any(m["role"] == "tool" for m in goal_messages)
                tools = [m for m in local.data[before + 1][-1]["messages"] if m["role"] == "tool"]
                assert len(tools) == 1 and tools[0]["tool_call_id"] == "c0"
                (call,) = [item for item in app.items() if item["type"] == "function_call"]
                assert call["name"] == "update_goal" and call["call_id"] == "c0"
                advertised = [t["function"]["name"] for t in local.data[before][-1]["tools"]]
                if "goals__update_goal" in advertised:
                    assert call["namespace"] == "goals"
                state = await app.call("thread/goal/get", args)
                assert state["goal"]["status"] == "complete", state["goal"]["status"]
                await restart(app, alternate)
                state = await app.call("thread/goal/get", args)
                assert state["goal"]["objective"] == objective and state["goal"]["status"] == "complete"
                assert (await app.ask("Review the finished task."))["status"] == "completed"
                context_items = [
                    item
                    for item in app.items()
                    if item.get("namespace") == "agent" and item.get("name") == "goal_objective"
                ]
                assert any(item["output"] == objective and "call_id" not in item for item in context_items)
                assert len(local.data) == before + 3 and local.data[-1][1] == alternate
                print(
                    "PASS",
                    model,
                    "fresh" if fresh else "mid-chat",
                    "goal, update_goal, restart, switch to",
                    alternate,
                    flush=True,
                )
            finally:
                await app.stop()


async def recover(model, alternate, *, fresh):
    """A goal refused by the old bridge must survive an unmodified disk restart."""
    checked = bridge.checked_input

    def previous(history):
        for i, item in enumerate(history):
            if isinstance(item, dict) and item.get("type") == "function_call_output" and "call_id" not in item:
                raise bridge.InvalidRequest(
                    f"Responses input[{i}].function_call_output.call_id requires a valid call ID"
                )
        return checked(history)

    with tempfile.TemporaryDirectory(prefix="q-replay-goal-") as directory:
        async with Fixtures() as local:
            app = App(Path(directory), local, model)
            try:
                await app.boot()
                await app.open()
                if not fresh:
                    assert (await app.ask("Can you help with a sample?"))["status"] == "completed"
                before = len(local.data)
                count = len(local.wire)
                args = {"threadId": app.thread}
                goal = "Check the fixture SILVER53, then mark complete."
                with patch.object(bridge, "checked_input", previous):
                    await app.call("thread/goal/set", {**args, "objective": goal})
                    failed = await asyncio.wait_for(app.finish(), 35)
                    assert failed["status"] == "failed" and "requires a valid call ID" in str(failed["error"])
                    assert len(local.data) == before and len(local.wire) == count + 1
                await restart(app, alternate)
                snapshot = (await app.call("thread/goal/get", args))["goal"]
                assert snapshot["objective"] == goal
                if snapshot["status"] == "active":
                    await app.call("thread/goal/set", {**args, "status": "paused"})
                local.response = "goal"
                await app.call("thread/goal/set", {**args, "status": "active"})
                result = await asyncio.wait_for(app.finish(), 35)
                assert result["status"] == "completed", result.get("error")
                assert (await app.call("thread/goal/get", args))["goal"]["status"] == "complete"
                assert len(local.data) == before + 2 and local.data[-1][1] == alternate
                assert any(
                    goal in str(m["content"]) for m in local.data[before][-1]["messages"] if m["role"] == "user"
                )
                print(
                    "PASS",
                    model,
                    "recover",
                    "fresh" if fresh else "mid-chat",
                    snapshot["status"],
                    "on",
                    alternate,
                    flush=True,
                )
            finally:
                await app.stop()


def tag(label, value):
    return f"<external_{label}>{value}</external_{label}>"


async def main():
    for model, alternate in ((Q, N), (N, Q)):
        await exercise(model, alternate, fresh=True)
        await exercise(model, alternate)
        await recover(model, alternate, fresh=True)
        await recover(model, alternate, fresh=False)


if __name__ == "__main__":
    asyncio.run(main())
