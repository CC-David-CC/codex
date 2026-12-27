"""Stdio bridge. Keep each app's registered command, environment and folder restrictions."""

import importlib
import json
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent


def menu(tools, app, adapter, examples):
    if adapter:
        tools = adapter.compact(tools)
    if not examples:
        return tools
    # Copy descriptions so repeated discovery never accumulates examples.
    by_name = {tool["name"]: dict(tool) for tool in tools}
    for recipe in json.loads((HERE / "recipes.json").read_text()).get(app, []):
        target = by_name.get(recipe["tool"])
        if target is None:
            continue
        calls = " → ".join(
            name + json.dumps(args, separators=(",", ":"))
            for name, args in recipe["steps"]
        )
        target["description"] += (
            f" Example (adapt paths and values). {recipe['note']} {calls}"
        )
    return list(by_name.values())


def serve(child, app, adapter, examples):
    if adapter:
        dispatch = adapter.session_dispatch() if app == "deck" else adapter.dispatch

    def forward(request):
        print(json.dumps(request), file=child.stdin, flush=True)
        if "id" in request and "method" in request:
            for line in child.stdout:
                reply = json.loads(line)
                if reply.get("id") == request["id"] and "method" not in reply:
                    return reply
                print(line, end="", flush=True)
            raise EOFError("Craft server exited")

    for line in sys.stdin:
        req = json.loads(line)
        method = req.get("method")
        if method == "tools/call" and adapter:

            def call(name, req=req, /, **args):
                params = dict(req["params"], name=name, arguments=args)
                reply = forward(dict(req, params=params))
                if "error" in reply:
                    raise ValueError(reply["error"]["message"])
                return reply["result"]

            try:
                result = dispatch(call, **req["params"])
            except (ValueError, KeyError, TypeError, IndexError, AttributeError) as exc:
                result = adapter.message(str(exc), True)
            reply = {"jsonrpc": "2.0", "id": req["id"], "result": result}
        else:
            reply = forward(req)
            if reply is None:
                continue
            if "result" in reply:
                if method == "initialize" and adapter:
                    reply["result"]["instructions"] = adapter.GUIDE
                elif method == "tools/list":
                    reply["result"]["tools"] = menu(
                        reply["result"]["tools"], app, adapter, examples
                    )
        print(json.dumps(reply), flush=True)


if __name__ == "__main__":
    app, mode, *command = sys.argv[1:]
    if app not in (
        "word",
        "deck",
        "solid",
        "grid",
        "pdf",
        "photo",
        "note",
        "prose",
    ) or mode not in (
        "examples",
        "plain",
    ):
        sys.exit("Unknown Craft profile")
    sys.path.insert(0, str(HERE))
    adapter = (
        importlib.import_module(app + "_compact")
        if app in ("word", "deck", "solid")
        else None
    )
    with subprocess.Popen(
        command,
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        text=True,
        encoding="utf-8",
    ) as child:
        serve(child, app, adapter, mode == "examples")
