"""Stdio bridge. Keep the registered command, environment and folder restrictions."""

import json
import os
import subprocess
import sys
from contextlib import nullcontext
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
        steps = (
            recipe.get("window_steps", recipe["steps"])
            if "--headless" not in sys.argv
            else recipe["steps"]
        )
        calls = " → ".join(
            name + json.dumps(args, separators=(",", ":")) for name, args in steps
        )
        # Some native descriptions assume a desktop window is already open.
        if "description" in recipe:
            target["description"] = recipe["description"]
        target["description"] += (
            f" Example (adapt paths and values). {recipe['note']} {calls}"
        )
    return list(by_name.values())


def serve(child, app, adapter, examples, link=None):
    dispatch = adapter.dispatch

    def send(request, target=None):
        server = child if target is None else target
        print(json.dumps(request), file=server.stdin, flush=True)
        if "id" in request and "method" in request:
            for line in server.stdout:
                reply = json.loads(line)
                if reply.get("id") == request["id"] and "method" not in reply:
                    return reply
                print(line, end="", flush=True)
            raise EOFError("Craft server exited")

    from session_paths import GUIDANCE, arguments, directory

    base = directory()
    session = nullcontext(send)
    if app == "solid" and adapter and base is not None:
        from solid_documents import Designs

        session = Designs(
            child,
            send,
            child.args,
            base,
            linked=link is not None or "--headless" not in child.args,
        )
    with session as forward:
        for line in sys.stdin:
            req = json.loads(line)
            method = req.get("method")
            if link is not None:
                try:
                    child = link.attach(req, forward) or child
                except (OSError, RuntimeError) as exc:
                    error = {
                        "content": [{"type": "text", "text": str(exc)}],
                        "isError": True,
                    }
                    print(
                        json.dumps(
                            {"jsonrpc": "2.0", "id": req.get("id"), "result": error}
                        ),
                        flush=True,
                    )
                    continue
            if method == "tools/call" and base:
                params = req["params"]
                if "arguments" in params:
                    params["arguments"] = arguments(
                        base, app, params["name"], params["arguments"]
                    )
            if method == "tools/call" and adapter:

                def call(name, req=req, /, **args):
                    params = dict(req["params"], name=name, arguments=args)
                    reply = forward(dict(req, params=params))
                    if "error" in reply:
                        raise ValueError(reply["error"]["message"])
                    return reply["result"]

                try:
                    result = dispatch(call, **req["params"])
                except (
                    ValueError,
                    KeyError,
                    TypeError,
                    IndexError,
                    AttributeError,
                ) as exc:
                    result = adapter.message(str(exc), True)
                reply = {"jsonrpc": "2.0", "id": req["id"], "result": result}
            else:
                reply = forward(req)
                if reply is None:
                    continue
                if "result" in reply:
                    if method == "initialize" and adapter:
                        instructions = adapter.GUIDE
                        if examples:
                            instructions += "\n" + (
                                HERE / "worked-example.txt"
                            ).read_text(encoding="utf-8")
                        reply["result"]["instructions"] = instructions
                    elif method == "tools/list":
                        reply["result"]["tools"] = menu(
                            reply["result"]["tools"], app, adapter, examples
                        )
            if base and method == "initialize" and "result" in reply:
                obj = reply["result"]
                obj["instructions"] = (
                    GUIDANCE
                    + "Project directory "
                    + json.dumps(str(base), ensure_ascii=False)
                    + ". "
                    + obj.get("instructions", "")
                )
            if base and method == "tools/list" and "result" in reply:
                for tool in reply["result"]["tools"]:
                    if tool["name"] == "agent_folders" or any(
                        x in tool["name"]
                        for x in ("_save", "save_", "open_", "_open", "export")
                    ):
                        tool["description"] = GUIDANCE + tool.get("description", "")
            print(json.dumps(reply), flush=True)


if __name__ == "__main__":
    app, mode, *command = sys.argv[1:]
    if app != "solid" or mode not in ("plain", "examples"):
        sys.exit("Start SolidCraft with server.py")
    sys.path.insert(0, str(HERE))
    import solid_compact as adapter

    # Keep the overview small when a drawing includes thousands of glyph outlines.
    if "SOLIDCRAFT_MCP_COMPACT" not in os.environ and "--compact" not in command:
        command = [*command, "--compact"]
    link_context = nullcontext()
    if (
        app == "solid"
        and os.getenv("QCODEX_SOLID_LINK") == "1"
        and "--headless" not in command
    ):
        from solid_link import Link

        link_context = Link(command)
        command = [*command, "--headless"]
    with (
        link_context as link,
        subprocess.Popen(
            command,
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            text=True,
            encoding="utf-8",
        ) as child,
    ):
        serve(child, app, adapter, mode == "examples", link)
