"""Resolve SolidCraft filenames against the original project directory."""

import os
import re
from pathlib import Path

SKETCH_FILES = (
    "sketch.drawing_bounds",
    "sketch.insert_dxf",
    "sketch.insert_svg",
    "sketch.insert_airfoil",
    "sketch.export_dxf",
    "sketch.export_svg",
)

# Keep the original working directory through the CLI and the editor service.
GUIDANCE = (
    "Use the QCodex project directory for relative filenames. The editor’s roots describe access. For a new file "
    "use a relative name. Preserve the current path for ordinary saves. "
    "Use another destination when requested. Check the result before confirming a save. "
)


def directory():
    if os.getenv("QCODEX_CRAFT_SESSION") != "1":
        raise RuntimeError("Start the managed SolidCraft profile with server.py.")
    return Path(os.getenv("QCODEX_CRAFT_DIRECTORY") or os.getcwd())


def file_name(base, value):
    if (
        not isinstance(value, str)
        or not value
        or value == "-"
        or re.match(r"^[a-zA-Z][\w+.-]*://", value)
    ):
        return value
    if value.startswith("~/"):
        value = os.path.expanduser(value)
    return str(base / value) if not os.path.isabs(value) else value


def arguments(base, app, tool, values):
    if not base or not isinstance(values, dict):
        return values
    result = dict(values)
    keys = {"path"}
    if tool == "file.copy":
        keys.add("destination")
    if tool in ("execute", "call_command") and isinstance(result.get("params"), dict):
        inner = result.get("command") or result.get("id") or result.get("name")
        if isinstance(inner, str) and (
            inner in SKETCH_FILES
            or inner.split(".")[0]
            in (
                "file",
                "doc",
                "document",
                "import",
                "export",
            )
        ):
            result["params"] = arguments(base, app, inner, result["params"])
    if tool == "batch" and isinstance(result.get("commands"), list):
        result["commands"] = [
            arguments(base, app, "execute", row) for row in result["commands"]
        ]
    for key in keys:
        if key in result:
            result[key] = file_name(base, result[key])
    return result
