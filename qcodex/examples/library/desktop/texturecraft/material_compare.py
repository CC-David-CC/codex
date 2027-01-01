"""Compare two linked TextureCraft finishes through one connected editor."""

import base64
from contextlib import contextmanager
import hashlib
import json
import math
import os
from pathlib import Path
import stat
import time
import zipfile

NAME = "material_compare"
DESCRIPTION = (
    "Create, save, reopen and preview two editable sphere projects from one linked MaterialCraft "
    "graph in a fresh TextureCraft session. Use this single tool for a before/after request. "
    "The first file keeps the original finish. The second changes one exposed opaque grayscale color. "
    "Uses the working folder. Existing output files can be replaced. The source is left alone."
)
PROPERTIES = {
    "source": {"type": "string", "description": "Source filename in this folder (.mcraft or .mcmat)."},
    "original": {"type": "string", "description": "First output filename (.tcraft), unchanged material."},
    "variant": {"type": "string", "description": "Second output filename (.tcraft), changed finish."},
    "parameter": {"type": "string", "description": "Exposed grayscale input ID or label."},
    "value": {"type": "number", "minimum": 0, "maximum": 1, "description": "New grayscale value."},
    "resolution": {"type": "integer", "enum": [128, 256, 512, 1024], "default": 256},
}
REQUIRED = ("source", "original", "variant", "parameter", "value")
PREVIEWS = {"render": "viewport_render", "window": "viewport_screenshot"}
TOOLS = {"session_inspect", "project_new", "material_load", "command_run", "project_save", "project_open"}


def menu(tools, examples, headless):
    names = {t["name"] for t in tools}
    result = []
    for tool in tools:
        if tool["name"] == "material_load" and ".mcraft" not in tool.get("description", ""):
            tool = dict(tool, description=(
                "Add a smart material (.tcmat), linked graph (.mcraft) or published material (.mcmat) "
                "above the selection. Linked fills require MaterialCraft. Use a project filename. Returns the layer ID."
            ))
        result.append(tool)
    preview = PREVIEWS["render" if headless else "window"]
    if NAME in names or not TOOLS.issubset(names) or preview not in names:
        return result
    text = DESCRIPTION
    if examples:
        text += (
            ' Example for Sea Glass. Call material_compare once with '
            '{"source":"SeaGlass.mcraft","original":"Polished.tcraft","variant":"Frosted.tcraft",'
            '"parameter":"wear","value":0.8,"resolution":256}. In this material wear drives roughness. '
            "A higher value softens the reflection. Use the two verified values in the reply."
        )
    result.append({
        "name": NAME,
        "description": text,
        "inputSchema": {
            "type": "object", "properties": PROPERTIES, "required": list(REQUIRED),
            "additionalProperties": False,
        },
    })
    return result


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def validate(args, base):
    require(isinstance(args, dict) and set(REQUIRED) <= args.keys() <= PROPERTIES.keys(),
            "Provide the source, original, variant, parameter and value. Resolution is optional.")
    value = args["value"]
    require(type(value) in (int, float) and 0 <= value <= 1, "Use a number between 0 and 1.")
    size = args.get("resolution", 256)
    require(type(size) is int and size in PROPERTIES["resolution"]["enum"], "Use a supported texture size.")
    key = args["parameter"]
    require(isinstance(key, str) and key.strip() and len(key) <= 256, "Name the exposed grayscale input.")
    seen = set()
    for field in ("source", "original", "variant"):
        name = args[field]
        extensions = (".mcraft", ".mcmat") if field == "source" else (".tcraft",)
        require(isinstance(name, str) and name == Path(name).name and "\\" not in name
                and name.isprintable() and Path(name).suffix.lower() in extensions,
                f"Use a single {field} filename in the working folder ending in {' or '.join(extensions)}.")
        require(name.casefold() not in seen, "Choose two different project filenames.")
        seen.add(name.casefold())
        path = base / name
        # Avoid overwriting aliases of another file. Native roots still govern all editor I/O.
        require(not path.is_symlink(), f"Use a regular file for {field}.")
        if field == "source":
            require(path.is_file(), "The linked material must be present in the working folder.")
        elif path.exists():
            require(path.is_file() and path.stat().st_nlink == 1, f"Use a distinct normal file for {field}.")
    return size


@contextmanager
def regular_file(path):
    with os.fdopen(os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK), "rb") as f:
        require(stat.S_ISREG(os.fstat(f.fileno()).st_mode), "Expected an ordinary project file.")
        yield f


def fingerprint(path):
    with regular_file(path) as f:
        return os.fstat(f.fileno()).st_size, hashlib.file_digest(f, "sha256").digest()


def check_source(path, package, expected):
    # The import process derives resource names from the material, even after the user renames a file.
    with regular_file(path) as f, zipfile.ZipFile(f) as archive:
        name = "resources/" + package
        require(archive.namelist().count(name) == 1, "Missing or ambiguous material in the saved project.")
        require(archive.getinfo(name).file_size == expected[0], "The saved material size changed.")
        with archive.open(name) as entry:
            require(hashlib.file_digest(entry, "sha256").digest() == expected[1],
                    "The saved layer does not contain the original material.")


def input_state(state, parameter, size, layer):
    require(state.get("projectOpen") is True and state["mesh"]["source"] == "builtin:sphere"
            and len(state["textureSets"]) == 1 and state["textureSets"][0]["resolution"] == size,
            "The requested sphere or its texture size changed.")
    fills = [item for item in state["layers"] if item.get("kind") == "fill"]
    require(len(fills) == 1 and fills[0]["visible"] and fills[0]["id"] == layer
            and state.get("selectedLayers") == [layer], "The linked fill or its selection changed.")
    link = fills[0]["fill"]["link"]
    entries = [p for p in link["params"] if parameter == p["id"]]
    if not entries:
        entries = [p for p in link["params"] if parameter.casefold() == p["label"].casefold()]
    require(len(entries) == 1, "Choose one exposed parameter by ID or label.")
    entry = entries[0]
    color = entry["value"]
    require(color["t"] == "color", "Choose an opaque grayscale color input.")
    r, g, b, a = color["v"]
    require(type(r) in (float, int) and 0 <= r <= 1 and r == g == b and a == 1,
            "Only opaque grayscale color inputs are supported.")
    return (link["package"], link["graph"], entry["id"], entry["label"]), r


def same(first, second):
    return math.isclose(first, second, abs_tol=1e-7)


def compare(forward, request, base, headless):
    """Use the original MCP connection, the session's path rules and the native file tools."""
    from session_paths import arguments as wire_args, returned_path

    saved, results, images = [], [], []
    stage = "inputs"

    def call(tool, **fields):
        nonlocal stage
        stage = tool
        args = wire_args(base, "texture", tool, fields)
        params = dict(request["params"], name=tool, arguments=args)
        reply = forward(dict(request, params=params))
        if "error" in reply:
            raise ValueError(reply["error"]["message"])
        returned_path("texture", tool, reply)
        data = reply["result"]
        texts = [part["text"] for part in data["content"] if part.get("type") == "text"]
        require(not data.get("isError"), " ".join(texts)[:440] or f"{tool} failed")
        if tool in PREVIEWS.values():
            pictures = [part for part in data["content"] if part.get("type") == "image"]
            require(len(pictures) == 1 and pictures[0]["mimeType"] == "image/png"
                    and base64.b64decode(pictures[0]["data"], validate=True).startswith(b"\x89PNG\r\n\x1a\n"),
                    "The editor did not return a PNG preview.")
            return pictures[0]
        require(len(texts) == 1, f"Expected one response from {tool}.")
        return json.loads(texts[0])

    def preview():
        if headless:
            return call("viewport_render", width=480, height=360)
        # Give a linked editor a frame to show the newly opened file.
        time.sleep(0.35)
        return call("viewport_screenshot", view="3d")

    try:
        args = request["params"]["arguments"]
        size = validate(args, base)
        first, second = args["original"], args["variant"]
        source, key, value = args["source"], args["parameter"], args["value"]
        for tool, filename in (("material_load", source), ("project_save", first), ("project_save", second)):
            adapted = wire_args(base, "texture", tool, {"path": filename})["path"]
            require(not Path(adapted).is_absolute(), "The working folder is outside the editor access roots.")
        source_id = fingerprint(base / source)
        state = call("session_inspect")
        require(state.get("projectOpen") is False or (
            state.get("project") == "Untitled" and state.get("path") is None
            and state.get("modified") is False and state["history"]["depth"] == 0
            and state["history"].get("redo") is None
        ), "Start a fresh session for this comparison. The active project was left alone.")
        call("project_new", name="Material comparison", mesh="sphere", resolution=size)
        layer = call("material_load", path=source)["layer"]
        identity, original = input_state(call("session_inspect"), key, size, layer)
        require(identity[0], "This layer has no linked material.")
        require(not same(value, original), "Choose a value different from the original finish.")

        def check(state, expected):
            name, actual = input_state(state, key, size, layer)
            require(name == identity and same(actual, expected), "The linked parameter does not match.")
            return actual

        def at_file(state, filename, command):
            # Linked inspections return an absolute path. Headless ones retain the root-relative spelling.
            wire = wire_args(base, "texture", command, {"path": filename})["path"]
            require(state.get("path") in (wire, str(base / filename)) and state["modified"] is False,
                    "The active file changed while checking it.")

        def save(filename):
            path = call("project_save", path=filename)["path"]
            require(Path(path) == base / filename, "The editor saved to an unexpected path.")
            saved.append(path)
            check_source(base / filename, identity[0], source_id)

        save(first)
        state = call("session_inspect")
        at_file(state, first, "project_save")
        check(state, original)
        update = call("command_run", id="material.link.set", params={
            "layer": layer, "id": identity[2], "value": [value, value, value, 1],
        })
        require(update.get("layer") == layer and update.get("cooked") is True,
                "The editor did not recalculate the linked maps.")
        check(call("session_inspect"), value)
        save(second)
        state = call("session_inspect")
        at_file(state, second, "project_save")
        check(state, value)

        # Both saves must finish before the two readbacks. Nothing is written during verification.
        for filename, expected in ((first, original), (second, value)):
            state = call("project_open", path=filename)
            at_file(state, filename, "project_open")
            check(state, expected)
            picture = preview()
            state = call("session_inspect")
            at_file(state, filename, "project_open")
            actual = check(state, expected)
            check_source(base / filename, identity[0], source_id)
            results.append({"file": filename, "value": float(format(actual, ".7g")), "reopened": True})
            images.append(picture)
        require(images[0]["data"] != images[1]["data"], "The two previews are identical. Check the visible effect.")
        require(fingerprint(base / source) == source_id, "The input material changed during comparison.")
        summary = {
            "source": source, "input": identity[2], "label": identity[3], "original": results[0],
            "variant": results[1], "active": second, "previews": [first, second],
        }
        return {"content": [{"type": "text", "text": json.dumps(summary, ensure_ascii=False)}, *images]}
    except (OSError, ValueError, KeyError, TypeError, AttributeError, IndexError, OverflowError,
            zipfile.BadZipFile, RuntimeError, EOFError) as error:
        detail = {"failed": stage, "reason": str(error)[:500], "confirmed_saves": saved, "readbacks": results}
        return {"isError": True, "content": [{"type": "text", "text": json.dumps(detail, ensure_ascii=False)}]}
