"""Small, stateless Qcodex views. Only user selections can authorize paid actions."""

import asyncio
import difflib
import json
import os
from pathlib import Path
import re
import sys
import subprocess
from uuid import UUID, uuid4

import fleet_rpc as rpc
import qcodex as q


def option(label, detail="", **action):
    return dict(label=label, detail=detail, action=action or None)


def menu(title, subtitle, options, **extra):
    return dict(title=title, subtitle=subtitle, options=options, **extra)


def request(thread, action, **attrs):
    data = dict(thread=str(UUID(thread)), action=action, **attrs)
    code, row = q.http_json(q.BASE + "/chat-cache", q.get_key(), data, timeout=160)
    if code != 200:
        error = row.get("error", {})
        msg = error.get("message") if isinstance(error, dict) else None
        if not isinstance(msg, str) or not msg.isprintable() or len(msg) > 240:
            msg = f"WebOS returned HTTP {code}. Check /jobs before retrying."
        raise RuntimeError(msg)
    if "job" in attrs and row.get("job") != attrs["job"]:
        raise RuntimeError("Wrong job receipt.")
    return row


def groups():
    registry = q.load_registry(q.discovery(q.get_key()))
    if not registry.get("discovered"):
        raise RuntimeError("Worker discovery is unavailable. Check /model.")
    return {m["id"]: m["worker_group"] for m in registry["models"]}


def pricing(group):
    rates = group.get("cc_per_1000")
    if not rates:
        return "Prices unavailable"
    return (
        f"{rates['input']:,} new · {rates['output']:,} output · {rates['disk']:,} disk · "
        f"{rates['ram']:,} RAM · {rates['resident']:,} resident CC per 1,000 tokens"
    )


def label(target):
    return target.removeprefix("qwen4-").replace("-gpu", " GPU").replace("-cpu", " CPU")


def picker(catalog, current, op):
    items = []
    for target, g in sorted(catalog.items()):
        if op in ("transfer", "prepare") and not target.endswith("-cpu"):
            continue
        desc = g["hardware"] + (" · vision" if g["vision"] else " · text")
        if g["maintenance"]:
            items.append(option(label(target), "Offline for maintenance"))
            continue
        title = label(target) + (" · current" if target == current else "")
        items.append(
            option(
                title,
                desc + f" · {g['slots']} slot" + ("s" if g["slots"] != 1 else ""),
                op=op,
                args=g["host"] + " " + g["processor"],
            )
        )
    return menu(
        "Choose a worker", "Select a group to check rates and actions. No charge to look.", items
    )


def worker(target, g, current=None):
    host, proc = g["host"], g["processor"]
    prompt = f"/btw --{proc} --on {host} "
    items = [
        option("Ask a saved side question", "Metered text answer in a separate branch", draft=prompt)
    ]
    if not g.get("jobs"):
        items.clear()
    if current == target and g.get("native_forks") is True:
        items.insert(0, option("Ask in a side conversation",
                               "Reuse this thread's matching prefix when available", draft="/btw "))
    if proc == "gpu":
        items.append(
            option(
                "Use for future main replies",
                "This chat only. The GPU may reread and bill the full history.",
                switch=target,
            )
        )
    else:
        items.extend(
            [
                option("Check copy price", op="transfer", args=host),
                option("Check optional warm-up", op="prepare", args=host),
            ]
        )
    text = (
        ("Read-only · remaining context and credit · no tools or thinking" if g.get("output_budget") == "remaining_context_and_credit" else f"Read-only · up to {g['max_output_tokens']:,} output tokens · no tools or thinking")
        if proc == "cpu"
        else "Full chat · tools available"
    )
    policy = g.get("image_policy")
    if g.get("vision") and isinstance(policy, dict):
        limit = policy.get("max_tokens_per_image")
        size = policy.get("max_request_bytes")
        if type(limit) is int and type(size) is int and 0 < limit <= 2**31 and 0 < size <= 2**40:
            text += f" · up to {limit:,} tokens/image · {size/2**20:g} MiB/request"
    return menu(label(target) + " · " + g["hardware"], text + " · " + pricing(g), items)


def parse(action):
    op = action["op"]
    args = action.get("args", "").strip()
    values = dict(action)
    if op == "btw":
        match = re.fullmatch(
            r"--(cpu|gpu)\s+--on\s+([a-z0-9-]+)(?:\s+--from\s+([0-9a-f-]+))?\s+(.+)", args, re.S
        )
        if not match:
            raise ValueError("Use /btw --cpu --on HOST QUESTION or /btw --gpu --on HOST QUESTION.")
        proc, host, turn, question = match.groups()
        values.update(op="ask", location=(host, proc), question=question)
        if turn:
            values["turn"] = str(UUID(turn))
    elif op in ("worker", "workers", "transfer", "prepare") and args:
        parts = args.split()
        if parts == ["--btw"] and op == "prepare":
            values["local"] = True
            return values
        if len(parts) == 1 and op in ("transfer", "prepare"):
            parts.append("cpu")
        if (
            len(parts) != 2
            or parts[1] not in ("cpu", "gpu")
            or (op in ("transfer", "prepare") and parts[1] != "cpu")
        ):
            raise ValueError("Use /worker HOST gpu, /worker HOST cpu, /transfer HOST or /prepare HOST.")
        values["location"] = tuple(parts)
    return values


def placement(thread, require_gpu=True):
    code, row = q.http_json(
        q.BASE + "/worker-placement?thread=" + str(UUID(thread)), q.get_key(), timeout=10
    )
    if (
        code != 200
        or not row.get("turn_id")
        or (require_gpu and not row["worker_group"].endswith("-gpu"))
    ):
        raise RuntimeError("Finish a GPU answer in this chat before using a CPU.")
    return row


def connection():
    remote = os.environ.get("QCODEX_FLEET_REMOTE")
    socket = None
    if remote:
        if not remote.startswith("unix:///"):
            raise RuntimeError("Saved forks require a local app server or its Unix socket.")
        socket = remote.removeprefix("unix://")
        for folder in (q.bridge_venv() / "lib").glob("python*/site-packages"):
            if (folder / "websockets").is_dir():
                sys.path.append(str(folder))
    program = [str(q.ROOT / "qcodex.py"), "--thinking", "off", "--timeout", "930"]
    return rpc.session(Path.cwd(), program, socket)


def summary(row):
    step = "" if row["kind"] in ("cpu", "gpu") else row["kind"] + " · "
    result = f"{label(row['target'])} · {step}{row['status']} · {row['charged_cc']:,} CC"
    if row["status"] in ("waiting", "running", "generated", "held"):
        return result.rpartition(" · ")[0] + " · charge pending"
    if row.get("evaluated") is not None:
        reused = sum(row[k] for k in ("resident", "host_ram", "local_disk"))
        result += f" · {reused:,} reused · {row['evaluated']:,} new"
    return result


def answer(row):
    return summary(row) + "\n" + row["job"] + ("\n" + row["answer"] if row.get("answer") else "")


def jobs(thread, a):
    if a["op"] == "jobs" and not a.get("args"):
        data = request(thread, "jobs")["jobs"]
        if not data:
            return dict(body="No worker jobs for this chat and key.")
        return menu(
            "Worker jobs",
            "Select to read a result or check cancellation.",
            [
                option(
                    summary(row),
                    row["created_at"][:19] + " UTC · " + row["job"][:8],
                    op="status",
                    job=row["job"],
                )
                for row in data
            ],
        )
    job = str(UUID(a.get("job") or a["args"]))
    row = request(thread, "cancel-job" if a["op"] == "cancel" else "job-status", job=job)
    if row["status"] in ("waiting", "running", "generated", "held"):
        items = [option("Check again", op="status", job=job)]
        if row["status"] in ("waiting", "running"):
            items.append(
                option(
                    "Cancel this job", "Work already performed can still cost CC.", op="cancel", job=job
                )
            )
        return menu(summary(row), "Original turn " + row["anchor"], items)
    return dict(body=answer(row))


async def submit(thread, a, kind):
    target, turn = a["target"], a["turn"]
    if kind == "btw":
        child = str(uuid4())
        request(thread, "begin-job", job=child, turn=turn, target=target, kind=kind)
        try:
            q.cpu_preparation(UUID(thread), UUID(turn), a["cap"], job=UUID(child), expected=a["proof"])
        except (RuntimeError, OSError, ValueError):
            state = request(thread, "job-status", job=child)
            if state["status"] == "waiting":
                request(thread, "cancel-job", job=child)
            raise
    else:
        async with connection() as client:
            parent = await rpc.read_thread(client, thread)
            if parent["modelProvider"] != "ncodex_webos":
                raise RuntimeError("Select a Qcodex conversation.")
            if not any(t["id"] == turn and t["status"] == "completed" for t in parent["turns"]):
                raise RuntimeError("Select a completed turn with /tree.")
            prep = (a["proof"], a["cap"]) if kind == "warm" else None
            child = await rpc.branch(
                client,
                parent["cwd"],
                target,
                thread,
                turn,
                side=True,
                terminal_cpu=kind != "gpu",
                preparation=prep,
            )
            request(thread, "begin-job", job=child, turn=turn, target=target, kind=kind)
            text = "Prepare the saved CPU branch." if prep else a["question"]
            try:
                await rpc.run(client, child, text)
            except (RuntimeError, OSError, ValueError):
                state = request(thread, "job-status", job=child)
                if state["status"] == "waiting":
                    raise RuntimeError(
                        "Worker did not accept this turn. Check /jobs and cancel the waiting job."
                    ) from None
                return state
    return request(thread, "job-status", job=child)


def offer_warm(thread, a):
    row = request(thread, "quote-cpu", target=a["target"])
    if row["turn"] != a["turn"] or row["model"] != a["target"]:
        raise RuntimeError("A different turn is now current. Check /cache.")
    price = row if a.get("local") else row.get("branch")
    if not price or not 0 < price["ram_cc"] <= price["disk_cc"] <= price["hold_cc"] <= 2400000:
        raise RuntimeError("No bounded preparation quote is available.")
    cap = price["hold_cc"]
    title = "Warm local /btw" if a.get("local") else "Warm saved CPU branches"
    info = (
        f"{label(a['target'])} · up to {price['disk_cc']:,} CC from disk or {price['ram_cc']:,} CC "
        f"from RAM · wallet hold up to {cap:,} CC. Eviction can end the benefit."
    )
    return menu(
        title,
        info,
        [
            option(
                "Approve preparation",
                f"Limit {cap:,} CC",
                **dict(a, op="warm", proof=price["quote"], cap=cap),
            )
        ],
    )


def after_copy(a, info):
    items = []
    intent = a["intent"]
    follow = dict(a, op=intent)
    if intent == "ask":
        items.append(
            option("Send the question now", "Normal metered inference, without extra warming.", **follow)
        )
    items.append(
        option(
            "Check optional warm-up", "Free quote. No question will be sent.", **dict(a, op="prepare")
        )
    )
    return menu("Checkpoint available", info, items, body=info)


def cpu(thread, a, group):
    host = group["host"]
    if a["op"] == "buy":
        row = q.copy_request(thread, host, confirm=a["confirm"], max_cc=a["limit"])
        if row["status"] != "posted":
            return dict(body="Copy " + row["status"] + ". Check /jobs before retrying.")
        return after_copy(a, f"{host} received the copy · {row['charged_cc']:,} CC charged.")
    current = placement(thread)
    turn = a.setdefault("turn", current["turn_id"])
    if turn != current["turn_id"]:
        raise RuntimeError("This turn has no current CPU source. Fork it on a GPU with /tree first.")
    if a["op"] == "warm":
        result = asyncio.run(submit(thread, a, "btw" if a.get("local") else "warm"))
        if a.get("question") and result["status"] == "completed":
            return menu(
                "Preparation finished",
                summary(result),
                [option("Send question", "Normal metered inference", **dict(a, op="ask"))],
                body=answer(result),
            )
        return dict(body=answer(result))
    if a["target"] != current["cpu"]:
        if not group["transfer"]:
            raise RuntimeError("Copies to this worker are unavailable for this account.")
        # Checking a delivered copy never queues another paid operation or
        # waits on an unrelated outbound transfer from this account.
        code, saved = q.http_json(
            q.BASE + "/chat-cache",
            q.get_key(),
            dict(action="quote-cpu", thread=thread, target=a["target"]),
            timeout=15,
        )
        if code == 200 and saved.get("model") == a["target"]:
            row = dict(turn=saved["turn"], status="ready")
        else:
            row = q.copy_request(thread, host)
        if row["turn"] != turn:
            raise RuntimeError("The chat advanced. Request a new quote.")
        if row["status"] == "quoted":
            cap = row["transfer_cc"]
            quote = f"{row['payload_bytes'] / 1048576:,.1f} MiB to {host} · {cap:,} CC for verified delivery only."
            return menu(
                "Copy the saved turn?",
                quote,
                [
                    option(
                        f"Approve copy for {cap:,} CC",
                        "Warming and answering are separate choices.",
                        **dict(a, op="buy", intent=a["op"], confirm=row["confirm"], limit=cap),
                    )
                ],
            )
    if a["op"] == "transfer":
        if a["target"] == current["cpu"]:
            request(thread, "quote-cpu", target=a["target"])
        return after_copy(
            dict(a, intent="transfer"), f"{host} already has this saved turn · 0 CC to copy."
        )
    if a["op"] == "prepare":
        return offer_warm(thread, a)
    return dict(body=answer(asyncio.run(submit(thread, a, "cpu"))))


def messages(t):
    return "\n".join(i["text"] for i in t["items"] if i["type"] == "agentMessage")


async def tree(thread, a):
    async with connection() as client:
        parent = await rpc.read_thread(client, thread)
        turns = {t["id"]: t for t in parent["turns"] if t["status"] == "completed"}
    if not turns:
        return dict(body="Finish a turn to browse this chat.")
    if "turn" not in a:
        back = []
        if parent.get("forkedFromId"):
            back.append(
                option(
                    "Open parent chat",
                    "Review /resume before opening",
                    draft="/resume " + str(UUID(parent["forkedFromId"])),
                )
            )
        return menu(
            "Conversation turns",
            "Choose an answer to inspect, compare or fork.",
            back
            + [
                option(f"Turn {i} · {tid[:8]}", " ".join(messages(t).split())[:110], op="tree", turn=tid)
                for i, (tid, t) in reversed(list(enumerate(turns.items(), 1)))
            ],
        )
    anchor = a["turn"]
    base = messages(turns[anchor])
    results = [
        r
        for r in request(thread, "jobs")["jobs"]
        if r["anchor"] == anchor and r["kind"] in ("gpu", "cpu") and r["status"] == "completed"
    ]
    if a.get("compare"):
        other = request(thread, "job-status", job=a["compare"])
        if other["anchor"] != anchor or not other.get("answer"):
            raise RuntimeError("Answer unavailable.")
        if a.get("left"):
            first = request(thread, "job-status", job=a["left"])
            if first["anchor"] != anchor or not first.get("answer"):
                raise RuntimeError("Answer unavailable.")
            base = first["answer"]
        diff = difflib.unified_diff(
            base.splitlines(), other["answer"].splitlines(), "first", "second", lineterm=""
        )
        return dict(body="\n".join(diff) or "The two answers match exactly.")
    items = [option("Read this answer", op="read", turn=anchor)]
    for g in groups().values():
        if g["maintenance"] or (g["processor"] == "cpu" and anchor != list(turns)[-1]):
            continue
        proc, host = g["processor"], g["host"]
        items.append(
            option(
                "Fork on " + host + " " + proc.upper(),
                "Metered. A GPU can reread history." if proc == "gpu" else "Short read-only answer.",
                draft=f"/btw --{proc} --on {host} --from {anchor} ",
            )
        )
    for row in results:
        items.append(option("Read " + summary(row), row["job"][:8], op="status", job=row["job"]))
        items.append(
            option(
                "Open saved " + label(row["target"]) + " branch",
                row["job"][:8] + " · review /resume before opening",
                draft="/resume " + str(UUID(row["job"])),
            )
        )
        items.append(
            option(
                "Compare with " + label(row["target"]),
                row["job"][:8],
                op="tree",
                turn=anchor,
                compare=row["job"],
                left=a.get("left"),
            )
        )
        if not a.get("left"):
            items.append(
                option(
                    "Use as first comparison answer",
                    row["job"][:8],
                    op="tree",
                    turn=anchor,
                    left=row["job"],
                )
            )
    if a["op"] == "read":
        return dict(body=base or "No answer text.")
    return menu(
        "Turn " + anchor[:8], "Compare against " + (a.get("left") or "the original answer"), items
    )


def team_api(data):
    """Internal typed JSON adapter. Credentials stay inside this launcher."""
    op = data.pop("op")
    if op == "groups" and not data:
        return groups()
    thread = str(UUID(data.pop("thread")))
    if op == "placement" and not data:
        return placement(thread)
    if op == "copy" and set(data) <= {"target", "confirm", "max_cc", "job"}:
        return q.copy_request(thread, **data)
    if op in ("quote-cpu", "begin-job", "job-status", "cancel-job", "copy-prefix"):
        return request(thread, op, **data)
    raise ValueError("Unsupported team operation")


def controller(data):
    program = Path.home() / ".local/bin/qtree"
    if not program.is_file():
        raise RuntimeError("Install qtree with team support on this machine.")
    try:
        response = subprocess.run(
            [program, "_team-ui"], input=json.dumps(data), text=True,
            capture_output=True, timeout=220, check=True,
        )
        return json.loads(response.stdout)
    except (ValueError, subprocess.SubprocessError):
        raise RuntimeError("Team controller unavailable. Check qtree team and /jobs.") from None


def dispatch(data):
    from project_card import add_job, add_result
    thread = str(UUID(data["thread"]))
    model = data["model"]
    a = parse(data["action"])
    op = a["op"]
    if (op in ("projects", "project", "team", "fanout", "result")
            or (op == "cancel" and "job" not in a) or op.startswith("team-")):
        if op == "result":
            return add_result(controller(data))
        return controller(data)
    if op in ("jobs", "tree") and not a.get("args"):
        view = jobs(thread, a) if op == "jobs" else asyncio.run(tree(thread, a))
        if op == "jobs":
            try:
                latest = controller(dict(data, action={"op": "team-code-latest"})).get("latest")
                if latest:
                    view = add_job(view, latest)
            except RuntimeError:
                pass
        if "options" in view:
            view["options"].append(option("Team runs", "See /team for more", op="team-jobs"))
        elif op == "jobs" and (Path.home() / ".local/bin/qtree").is_file():
            try:
                runs = controller(dict(data, action={"op": "team-jobs"}))
                if runs.get("options"):
                    return runs
            except RuntimeError:
                pass
        return view
    if op in ("jobs", "status", "cancel"):
        return jobs(thread, a)
    if op in ("tree", "read"):
        return asyncio.run(tree(thread, a))
    catalog = groups()
    if "location" in a:
        location = a.pop("location")
        matches = [name for name, info in catalog.items()
                   if (info["host"], info["processor"]) == location]
        if len(matches) != 1:
            raise RuntimeError("Choose an available host and processor from /workers.")
        a["target"] = matches[0]
    if op in ("transfer", "prepare", "ask") and catalog.get(model, {}).get("jobs") is False:
        raise RuntimeError("This worker has no saved jobs. Use /btw QUESTION to fork the current conversation.")
    if a.get("local") and not a.get("target"):
        a["target"] = placement(thread)["cpu"]
    if "target" not in a:
        return picker(catalog, model, op if op != "workers" else "worker")
    target = a["target"]
    g = catalog.get(target)
    if not g or g["maintenance"]:
        raise RuntimeError("Worker unavailable. See /workers.")
    if op in ("worker", "workers"):
        return worker(target, g, current=model)
    if not g.get("jobs"):
        raise RuntimeError("Worker jobs are disabled.")
    if target.endswith("-cpu"):
        return cpu(thread, a, g)
    if op != "ask":
        raise RuntimeError("Select a CPU for checkpoint operations.")
    if not a.get("turn"):
        a["turn"] = placement(thread, require_gpu=False)["turn_id"]
    return dict(body=answer(asyncio.run(submit(thread, a, "gpu"))))


def serve():
    try:
        data = json.load(sys.stdin)
        result = dispatch(data)
    except (RuntimeError, OSError, ValueError, KeyError, TypeError, IndexError) as exc:
        result = {"error": str(exc)[:320] or "Worker unavailable. Check /jobs."}
    print(json.dumps(result))
    return 0
