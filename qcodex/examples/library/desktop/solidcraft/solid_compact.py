"""Compact SolidCraft MCP adapter with checked stock and drilling operations."""

import json
import math
import sys
from pathlib import Path

GUIDE = (
    "A new design is an unsaved draft. To resume a design, execute document.list with params {}, then document.activate with its document_id. "
    "Save all intended work before ending a background session. "
    "For section areas use execute inspect.section.measure, read unmeasured and report any subtotal and independent estimate separately. Never edit or undo to measure. "
    "Use create_part on an empty design for plates, disks, spacers and through holes. "
    "For other work inspect_design, then list_commands and describe_command before batch. "
    "For fillets and chamfers use edge midpoint coordinates. Edge indices change after edits. Measure before saving. Dimensions are in mm."
)
TOOLS = {
    "inspect_design": "Use {} for full design, bodies and timeline. For dimensions run execute parameters.list.",
    "measure": "Check dimensions, volume and closure. Defaults to summary.",
    "body_topology": "Inspect body faces and edges for precise editing.",
    "open": "Open a design or STEP file. To switch to an open draft, execute document.activate with its document_id.",
    "save": "Save in place. First save without a path uses an available title.sc in the project directory. A new path is Save As and becomes current. Pass overwrite for a requested replacement.",
    "export": "Export the design, for example to STEP or STL.",
    "screenshot": "Render a view to check the design.",
    "list_commands": "Search for command ids by filter. Shows up to 12 by default.",
    "describe_command": "Get exact parameters for a command id before use.",
    "execute": "Execute one documented command.",
    "batch": "Run documented commands in sequence with rollback on error by default.",
    "set_parameter": "Set a named design parameter by value or expression.",
    "undo": "Undo the last design edit.",
    "redo": "Redo an undone design edit.",
    "new_design": "Start a separate unsaved draft. Optional name is a title, never a path. Save to write a file. Keep its document_id.",
    "skill_reference": "Read a bundled reference on demand.",
}
NUMBER = {"type": "number", "exclusiveMinimum": 0}
HOLE = {
    "type": "object",
    "additionalProperties": False,
    "required": ["x", "y", "diameter"],
    "properties": {
        "x": {"type": "number"},
        "y": {"type": "number"},
        "diameter": NUMBER,
    },
}
PART = {
    "name": "create_part",
    "description": (
        "Make rectangular stock (length X, width Y, origin at minimum corner) or "
        "round stock (diameter, centered on origin) in an empty design. Thickness along +Z. "
        "Optional through holes at XY centers. Checks volume and size. Save separately."
    ),
    "inputSchema": {
        "type": "object",
        "required": ["thickness"],
        "additionalProperties": False,
        "properties": {
            "length": NUMBER,
            "width": NUMBER,
            "diameter": NUMBER,
            "thickness": NUMBER,
            "holes": {"type": "array", "items": HOLE, "maxItems": 16},
        },
    },
}


def compact(tools):
    out = [PART]

    def shorten(schema):
        if isinstance(schema, dict):
            if len(schema.get("description", "")) > 140:
                schema.pop("description")
            for v in schema.values():
                shorten(v)

    for t in tools:
        name = t["name"]
        if name not in TOOLS:
            continue
        t["description"] = TOOLS[name]
        schema = t["inputSchema"]
        shorten(schema)
        props = schema["properties"]
        if "document" in props and "--headless" in sys.argv:
            props["document"] = {
                "type": "string",
                "description": "Use the document_id returned by execute document.list.",
            }
        if name in ("new_design", "open") and "new_tab" in props:
            props["new_tab"]["description"] = (
                "Keep a separate tab. Unsaved edits are preserved."
            )
        if name == "new_design":
            props["name"].update(
                {
                    "minLength": 1,
                    "maxLength": 240,
                    "description": "Optional design title, up to 240 UTF-8 bytes. No path separators.",
                }
            )
        if name == "inspect_design":
            # The native schema accepts arbitrary strings, but the CLI rejects
            # all except these two compact views. Keep the boolean alternatives.
            for key, view in (("timeline", "summary"), ("bodies", "names")):
                for option in props.get(key, {}).get("anyOf", []):
                    if option.get("type") == "string":
                        option["enum"] = [view]
        if name in ("execute", "batch"):
            for key in (
                "expect",
                "verbose",
                "timings",
                "profile",
                "path",
                "coalesce_parameters",
            ):
                props.pop(key, None)
        if name == "batch":
            schema["required"] = ["commands"]
        out.append(t)
    return out


def message(value, error=False):
    return {
        "content": [{"type": "text", "text": json.dumps(value, separators=(",", ":"))}],
        "isError": error,
    }


def read(call, name, **args):
    r = call(name, **args)
    s = r["content"][0]["text"]
    if r.get("isError"):
        raise ValueError(s)
    return json.loads(s)


def number(n):
    return type(n) in (int, float) and math.isfinite(n)


def create(call, thickness, length=None, width=None, diameter=None, holes=()):
    round_part = diameter is not None
    dims = [diameter, thickness] if round_part else [length, width, thickness]
    if (
        round_part
        and (length is not None or width is not None)
        or not all(number(n) and n > 0 for n in dims)
    ):
        raise ValueError(
            "Use positive thickness with either length and width or diameter."
        )
    if not isinstance(holes, (list, tuple)) or len(holes) > 16:
        raise ValueError("Supply up to 16 holes.")
    if round_part:
        radius = diameter / 2
        area = math.pi * radius**2
        base = {
            "command": "solid.cylinder",
            "params": {"diameter": diameter, "height": thickness},
        }
        bounds = [-radius, -radius, 0], [radius, radius, thickness]
    else:
        area = length * width
        base = {
            "command": "solid.box",
            "params": {"length": length, "width": width, "height": thickness},
        }
        bounds = [0, 0, 0], [length, width, thickness]
    steps = [base]
    centers = []
    for hole in holes:
        if (
            not isinstance(hole, dict)
            or set(hole) != {"x", "y", "diameter"}
            or not all(map(number, hole.values()))
        ):
            raise ValueError("Each hole requires numeric x, y and diameter.")
        x, y, r = hole["x"], hole["y"], hole["diameter"] / 2
        clearance = (
            radius - math.hypot(x, y)
            if round_part
            else min(x, y, length - x, width - y)
        )
        if not 0 < r < clearance or any(
            math.hypot(x - a, y - b) <= r + c for a, b, c in centers
        ):
            raise ValueError(
                "Holes must lie inside the part without touching each other or the edge."
            )
        centers.append((x, y, r))
        area -= math.pi * r * r
        steps.append(
            {
                "command": "solid.hole",
                "params": {"position": [x, y, thickness], "diameter": 2 * r},
            }
        )
    design = read(call, "inspect_design")
    if any(design.get(k) for k in ("bodies", "sketches", "timeline", "active_sketch")):
        raise ValueError(
            "Design is not empty. Inspect it and edit in place or start an empty design."
        )
    result = read(call, "batch", commands=steps, rollback=True)
    if not result.get("ok"):
        raise ValueError(str(result)[:600])
    measured = read(call, "measure", summary=True)
    body = measured["bodies"][0]
    if (
        measured["body_count"] != 1
        or not body["closed"]
        or not math.isclose(body["volume_mm3"], area * thickness, rel_tol=0.0001)
        or any(
            abs(a - b) > 0.01
            for k, xyz in zip(("min", "max"), bounds)
            for a, b in zip(body["bbox"][k], xyz)
        )
    ):
        raise ValueError(
            "Part created but failed dimensional checks. Inspect before saving."
        )
    return message(dict(verified=True, holes=len(holes), saved=False, **body))


def dispatch(call, name, arguments=None, **metadata):
    if arguments is not None and not isinstance(arguments, dict):
        raise ValueError("Provide an object with tool arguments.")
    args = dict(arguments or {})
    if name == "create_part":
        return create(call, **args)
    if name not in TOOLS:
        raise ValueError("Unavailable in compact mode. Restart with --full-tools.")
    if name == "inspect_design":
        # Some clients send a view name despite the boolean schema.
        for key in ("timeline", "bodies"):
            value = args.get(key)
            if isinstance(value, str) and value.lower() in (
                "true",
                "full",
                "false",
                "none",
            ):
                args[key] = value.lower() in ("true", "full")
    if name == "list_commands":
        args.setdefault("compact", True)
        args.setdefault("limit", 12)
    if name == "measure" and not args.get("items"):
        if args.get("items") == []:
            args.pop("items")
        args.setdefault("summary", True)
    if name == "batch":
        args.setdefault("rollback", True)
    if (
        name in ("open", "save", "export")
        and args.get("path")
        and "--allow-path" in sys.argv
    ):
        args["path"] = str(
            Path(sys.argv[sys.argv.index("--allow-path") + 1]) / args["path"]
        )
    reply = call(name, **args)
    if name == "execute" and args.get("command") == "inspect.section.measure":
        from solid_sections import describe

        return describe(call, args, reply)
    return reply
