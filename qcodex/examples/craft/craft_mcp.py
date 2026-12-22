"""Stdio bridge. Keep each app's registered command, environment and folder restrictions."""

import importlib
import json
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
NOTES = {
    "grid": "Use returned write_folder. Check B4 equals 60.",
    "word": "Use the returned numeric doc.",
    "deck": "Slide indices start at zero.",
    "solid": "Empty design. Check volume near 2010.62 mm³.",
    "pdf": "Use authorized absolute paths and returned numeric doc. Check one page.",
}


def example(app):
    steps = json.loads((HERE / "recipes.json").read_text())[app]
    recipe = " → ".join(
        name + json.dumps(args, separators=(",", ":")) for name, args in steps
    )
    target = (
        "tool_call" if app == "pdf" else "write_range" if app == "grid" else steps[0][0]
    )
    return target, " Example (adapt paths and values). " + NOTES[app] + " " + recipe


def menu(tools, app, adapter, examples):
    if adapter:
        tools = adapter.compact(tools)
    if examples:
        target, hint = example(app)
        for index, t in enumerate(tools):
            if t["name"] == target:
                tools[index] = dict(t, description=t["description"] + hint)
    return tools


def serve(child, app, adapter, examples):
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
                result = adapter.dispatch(call, **req["params"])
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
    if app not in NOTES or mode not in ("examples", "plain"):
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
