"""Direct app-server integration checks. Only synthetic messages and local tools."""

import asyncio
import os
import tempfile
from pathlib import Path

from appflow import App, Fixtures
from rapid import N, Q


def check(b, why):
    if not b:
        raise AssertionError(why)


def tools(body):
    return [i for i in body["messages"] if i.get("role") == "tool"]


def verify_pairs(items):
    calls = [i["call_id"] for i in items if i["type"] == "function_call"]
    results = [i["call_id"] for i in items if i["type"] == "function_call_output"]
    check(len(set(calls)) == len(calls) and sorted(calls) == sorted(results), "incomplete or duplicate calls")
    return calls


def verdict(origin, what, passed=True):
    print("CHECK", origin, what, "PASS" if passed else "FAIL", flush=True)
    check(passed, what)


async def verify(origin, target):
    with tempfile.TemporaryDirectory(prefix="qcodex-native-") as d:
        async with Fixtures() as local:
            app = App(Path(d), local, origin)
            try:
                await app.boot()
                await app.open()

                async def turn(label, mode="normal", want="completed", n=1):
                    pos = len(local.data)
                    event = await app.ask(label, mode)
                    status = event["status"]
                    check(status == want, (mode, status, want, str(event.get("error"))[:180]))
                    check(len(local.data) == pos + n, (mode, n, len(local.data) - pos))
                    check(
                        all(row[1] == app.model for row in local.data[pos:]),
                        "turn switched worker unexpectedly",
                    )
                    return event

                await turn("Check SAGE42")
                verdict(origin, "normal", any(i.get("role") == "assistant" for i in app.items()))
                await turn("Recall sample", "reason")
                verdict(origin, "reasoning-only", app.items()[-1]["type"] == "reasoning")
                await turn("Read fixture", "tool", n=2)
                t = tools(local.data[-1][-1])
                check(len(t) == 1 and r"MARK0\x00END0" in t[0]["content"], "escaped output")
                check(
                    any(
                        "Consider sample" in str(i.get("reasoning_content"))
                        for i in local.data[-1][-1]["messages"]
                    ),
                    "lost reasoning",
                )
                verdict(origin, "tool-only with binary output", len(verify_pairs(app.items())) == 1)
                await turn("Two local commands", "parallel", n=2)
                verdict(
                    origin,
                    "parallel tools",
                    len(verify_pairs(app.items())) == 3 and len(tools(local.data[-1][-1])) == 3,
                )
                await turn("Combine them", "combo", n=2)
                before = app.items()
                calls = verify_pairs(before)
                check(len(calls) == 5, "mixed reply")
                check(
                    sum(1 for i in before if "\x00" in str(i.get("output", ""))) == 5,
                    "raw legacy history changed",
                )
                verdict(origin, "reasoning + answer + concurrent calls in one turn")
                if os.getenv("QUPGRADE"):
                    assert app.cmd[0] == os.path.realpath(os.environ["QFIX_BIN"])
                    app.cmd[0] = os.path.realpath(os.environ["QUPGRADE"])
                await app.restart(origin)
                await turn("Recover the saved session")
                check(
                    all(
                        "\x00" not in x["content"] and r"\x00" in x["content"]
                        for x in tools(local.data[-1][-1])
                    ),
                    "legacy NUL leak",
                )
                check(
                    verify_pairs(app.items()) == calls and len(tools(local.data[-1][-1])) == 5,
                    "duplicate or missing tool after resume",
                )
                verdict(origin, "native process restart + resumption of malformed output")
                app.model = target
                await turn("Change model on this thread")
                check(
                    verify_pairs(app.items()) == calls and len(tools(local.data[-1][-1])) == 5,
                    "live switch dropped calls",
                )
                verdict(origin, "switch to other worker without restart")
                app.model = origin
                await turn("Back to original")
                verdict(origin, "switch back on the same thread", len(tools(local.data[-1][-1])) == 5)
                for bad in ["bad", "cut", "length", "bogus", "quota"]:
                    failure = await turn("Observe " + bad, bad, "failed")
                    message = failure["error"]["message"]
                    check(verify_pairs(app.items()) == calls, "partial call persisted")
                    check(not any(row[0] == "tool" for row in local.data[-1:]), "unexpected tool")
                    if bad == "bogus":
                        check("function_call.arguments" in message, ("wrong error", message[:120]))
                    if bad == "cut":
                        check("interrupt" in message or "disconnect" in message, ("wrong cut", message[:120]))
                    if bad == "length":
                        check("max_output_tokens" in message, "wrong length failure")
                    if bad in ("cut", "length", "bogus"):
                        await app.restart(origin)
                    await turn("Next valid turn after " + bad)
                    check(
                        verify_pairs(app.items()) == calls and len(tools(local.data[-1][-1])) == 5,
                        "deferred invalid tool",
                    )
                    verdict(origin, "recover " + bad + " without silent retry or tool dispatch")
                local.waiting.clear()
                tid = await app.start("Stop before arguments are complete", "wait")
                await asyncio.wait_for(local.waiting.wait(), 12)

                async def interrupt(turn_id):
                    await app.call("turn/interrupt", {"threadId": app.thread, "turnId": turn_id})
                    stopped = next(
                        (
                            e["params"]["turn"]
                            for e in app.events
                            if e["method"] == "turn/completed" and e["params"]["turn"]["id"] == turn_id
                        ),
                        None,
                    )
                    if not stopped:
                        stopped = await asyncio.wait_for(app.finish(turn_id), 12)
                    check(stopped["status"] in ("interrupted", "cancelled"), "wrong stop")

                await interrupt(tid)
                local.continue_response.set()
                await app.restart(origin)
                await turn("After explicit stop and restart")
                verdict(origin, "explicit stop during tool generation", verify_pairs(app.items()) == calls)
                blocker = Path(d) / "other"
                blocker.mkdir()
                other = App(blocker, local, origin)
                try:
                    await other.boot()
                    await other.open()
                    local.continue_response.clear()
                    local.waiting.clear()
                    active = await other.start("Hold a single worker slot", "hold")
                    await asyncio.wait_for(local.waiting.wait(), 10)
                    pos = len(local.data)
                    for stop in (True, False):
                        sent = len(local.wire)
                        waiting = await app.start("Cancel my wait" if stop else "Wait my turn")
                        async with asyncio.timeout(10):
                            while len(local.wire) == sent:
                                await asyncio.sleep(0.02)
                        check(local.wait_seconds[-1] == 60, "missing wait preference")
                        await asyncio.sleep(0.4)
                        check(len(local.data) == pos, "dispatched to a busy worker")
                        if stop:
                            await interrupt(waiting)
                            await asyncio.sleep(0.5)
                    local.continue_response.set()
                    check((await other.finish(active))["status"] == "completed", "first session failed")
                    check((await app.finish(waiting))["status"] == "completed", "second session failed")
                    check(len(local.data) == pos + 1, "dispatched a cancelled wait or lost a turn")
                    verdict(origin, "two app-servers, stop while queued, dispatch exactly once")
                finally:
                    local.continue_response.set()
                    await other.stop()
                timed_out = await turn("Wait ended", "capacity_wait_ended", "failed")
                check("still busy" in timed_out["error"]["message"], "wrong capacity diagnosis")
                verdict(origin, "capacity timeout is distinct from quota")
                for code in ["tier_busy", "account_busy"]:
                    start = len(local.data)
                    await turn("Busy worker", code, n=2)
                    first, second = local.data[start:]
                    check(first[2] and first[2:] == second[2:], "retry identity changed")
                    first_wait, retry_wait = local.wait_seconds[-2:]
                    check(0 < retry_wait < first_wait <= 60, "a retry restarted the wait")
                    verdict(origin, "429 " + code + " with stable identity")
                pos = len(local.data)
                local.waiting.clear()
                tid = await app.start("Stop while waiting for capacity", "hard_busy")
                await asyncio.wait_for(local.waiting.wait(), 12)
                await asyncio.sleep(0.2)
                await interrupt(tid)
                local.response = "normal"
                await asyncio.sleep(1.6)
                check(len(local.data) == pos + 1, "another attempt after stop")
                await turn("New turn after cancelling a wait")
                verdict(origin, "Stop cancels capacity backoff")
                pos = len(local.data)
                failed = await turn("Exhaustion", "hard_busy", "failed", n=10)
                check("still busy" in failed["error"]["message"], "wrong busy-worker diagnosis")
                local.response = "normal"
                check(len({r[2] for r in local.data[pos:]}) == 1, "idempotency lost on exhaustion")
                await turn("Continue after capacity returns")
                verdict(origin, "bounded exhaustion then manual recovery")
                await app.restart(target)
                await turn("Reopen with the other model")
                projected = local.data[-1][-1]["messages"]
                check(sum(1 for i in projected if i.get("reasoning_content")) >= 2, "reasoning missing")
                check(len(tools(local.data[-1][-1])) == 5, "model switch missing results")
                verdict(origin, "switch to " + target, verify_pairs(app.items()) == calls)
                local.response = "compact"
                await app.call("thread/compact/start", {"threadId": app.thread})
                event = await app.finish()
                check(event["status"] == "completed", ("compact", event.get("error")))
                check(any(i["type"] == "compacted" for i in app.history()), "not compacted")
                await app.restart(origin)
                await turn("Check state after compact and resume")
                check(
                    "STATE sample code SAGE42" in str(local.data[-1][-1]["messages"]), "lost compacted summary"
                )
                check(len(tools(local.data[-1][-1])) == 0, "replayed tool across compaction")
                verdict(origin, "compact + restart + switch back")
            finally:
                local.continue_response.set()
                await app.stop()


async def main():
    for origin, target in ((Q, N), (N, Q)):
        await verify(origin, target)
    print("NATIVE COMPLETE", flush=True)


if __name__ == "__main__":
    asyncio.run(main())
