"""Compact SolidCraft MCP adapter with checked stock and drilling operations."""

import json
import math
import os
import sys
from pathlib import Path

GUIDE = (
    "A new design is an unsaved draft. To resume a design, execute document.list with params {}, then document.activate with its document_id. "
    "Save requested edits. A blank tab can stay unsaved. Reopen the output for read-only verification. "
    "For flat profiles use sketch.inspect with curve_offset 0 and read the net area from largest_profile. "
    "Only for cuts through solid bodies use inspect.section.measure. Read unmeasured and report any subtotal and independent estimate separately. Never edit or undo to measure. "
    "Use create_part on an empty design for plates, disks, spacers and through holes. "
    "For a flat .dxf use import_dxf directly. Save separately. "
    "For other work inspect_design, then list_commands and describe_command before batch. "
    "Only use the midpoint shortcut on new fillets and chamfers. For a stale edge name pick a different point on the intended edge in a copy. When a saved body is kept, earlier edits stay hidden until a separate action such as Use Rebuilt Body. Edge indices change after edits. Measure before saving. Dimensions are in mm."
)
TOOLS = {
    "inspect_design": "Read a design and its timeline warnings. For multiple files pass document from open. Use execute sketch.inspect with label_offset or curve_offset 0 for sketch details.",
    "measure": "Use {} for body dimensions, volume and closure. Read bbox_size_mm_xyz for outer size and plate_check for holes when present. A mismatch means the solid differs from the perforated sketch.",
    "body_topology": "Inspect body faces and edges for precise editing.",
    "open": "Open a design or STEP file. Keep document_id and warnings. Inspect that document even if errors is zero. Save As uses a new path.",
    "save": "Save in place. First save without a path uses an available title.sc in the project directory. A new path is Save As and becomes current. Pass overwrite for a requested replacement.",
    "export": "Export the design, for example to STEP or STL.",
    "screenshot": "Render a view to check the design.",
    "list_commands": "Search for command ids by filter. Shows up to 12 by default.",
    "describe_command": "Get exact parameters for a command id before use.",
    "execute": "Use command (singular) and params for one operation. For sketch.inspect use exactly one page type per call. Set curve_offset to 0 for linework or label_offset to 0 for text. To edit, run sketch.edit first.",
    "batch": "Use commands (plural) for edits to one design. Run tab changes separately. Rollback on error is on by default.",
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


DXF = {
    "name": "import_dxf",
    "description": (
        "Open a flat DXF as a new unsaved XY design. Creates a Drawing sketch for linework and a Text sketch for editable labels. "
        "Use this directly for a DXF. It starts its own design and reads the drawing at its existing scale. Save separately."
    ),
    "inputSchema": {
        "type": "object",
        "required": ["path"],
        "additionalProperties": False,
        "properties": {
            "path": {
                "type": "string",
                "minLength": 1,
                "description": "An existing .dxf drawing in the project or at another permitted path.",
            },
            "title": {
                "type": "string",
                "minLength": 1,
                "description": "Optional title for the unsaved design.",
            },
            "sketch_name": {
                "type": "string",
                "minLength": 1,
                "description": "Name of the linework sketch. Defaults to Drawing.",
            },
        },
    },
}


def import_dxf(call, path, title=None, sketch_name="Drawing"):
    """Read through the native file policy and pin insertion to the new document."""
    from solid_documents import check_title

    if not isinstance(path, str) or Path(path).suffix.lower() != ".dxf":
        raise ValueError(
            "Choose an existing DXF. For a PDF, first export an editable DXF with CADCraft."
        )
    if title is not None:
        check_title(title)
    check_title(sketch_name)
    if sketch_name.casefold() == "text":
        raise ValueError(
            "Choose another name for the linework. Text is used for editable labels."
        )

    # The read is independent of the active sketch. Reject missing or inaccessible
    # drawings before opening a tab. Let the editor enforce its own read roots.
    size = read(
        call,
        "execute",
        command="sketch.drawing_bounds",
        params={"path": path, "format": "dxf"},
    )
    opts = {"new_tab": True}
    if title is not None:
        opts["name"] = title
    created = read(call, "new_design", **opts)
    document = created.get("document_id")
    if not isinstance(document, str) or not document.strip():
        raise ValueError(
            "Could not identify the new draft. No insert was sent. Check document.list."
        )
    try:
        result = read(
            call,
            "execute",
            document=document,
            command="sketch.insert_dxf",
            params={
                "path": path,
                "name": sketch_name,
                "plane": "XY",
                "text_sketch": True,
            },
        )
    except (ValueError, KeyError, TypeError) as error:
        raise ValueError(
            f"Check unsaved document {document} before retrying the DXF import. {error}"
        ) from error
    if not isinstance(result, dict) or result.get("sketch") is None:
        raise ValueError(
            f"Check unsaved document {document}. The importer did not identify a linework sketch."
        )
    if result.get("texts") and result.get("text_sketch") in (None, result["sketch"]):
        return message(
            {
                "document_id": document,
                "error": "The labels were not separated. Inspect the draft before saving.",
                "receipt": result,
            },
            True,
        )
    return message(
        {
            **result,
            "document_id": document,
            "source_bounds_mm": size,
            "saved": False,
            "next": "Check warnings and dimensions. Use execute sketch.inspect with curve_offset 0 for linework or label_offset 0 on the text_sketch ID for editable text. Save to a new .sc path when ready.",
        }
    )


def compact(tools):
    out = [PART, DXF]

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
        if "document" in props:
            props["document"] = {
                "type": "string",
                "minLength": 1,
                "description": "Omit for the linked design. To target another, copy its exact document_id from document.list. Never guess a tab number.",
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
            if "sketches" in props:
                props["sketches"]["description"] = (
                    "Omit for a summary. Large all-sketch reads return counts. Use execute sketch.inspect for one sketch."
                )
                for option in props["sketches"].get("anyOf", []):
                    if option.get("type") == "string":
                        option["enum"] = ["summary", "full", "all"]
            # The native schema accepts arbitrary strings, but the CLI rejects
            # all except these two compact views. Keep the boolean alternatives.
            for key, view in (("timeline", "summary"), ("bodies", "names")):
                for option in props.get(key, {}).get("anyOf", []):
                    if option.get("type") == "string":
                        option["enum"] = [view]
        if name == "execute":
            props["raw_sketch"] = {
                "type": "boolean",
                "description": "Only for sketch.inspect. Set true to include all glyph curves even in a very large text sketch.",
            }
            props["curve_offset"] = {
                "type": "integer",
                "minimum": 0,
                "description": "Only for sketch.inspect on linework. Start at 0 for profiles and curve IDs. Omit label_offset.",
            }
            props["label_offset"] = {
                "type": "integer",
                "minimum": 0,
                "description": "Only for sketch.inspect on text. Start at 0 for label IDs, then use next_offset. Omit curve_offset.",
            }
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


def read(call, name, /, **args):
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


def label_page(reply, offset, *, automatic=False):
    """Fetch text links without the curves that describe the outlines of their glyphs."""
    if reply.get("isError"):
        return reply
    sketch = json.loads(reply["content"][0]["text"])
    links = sketch.get("links")
    if automatic and (
        not isinstance(links, list)
        or not any(
            isinstance(item, dict) and item.get("kind") == "text" for item in links
        )
    ):
        return reply
    if not isinstance(links, list):
        raise TypeError("The sketch inspection did not include its links.")
    sources = [link for link in links if link.get("kind") == "text"]
    if offset > len(sources):
        raise ValueError("label_offset is past the end of the sketch labels.")
    labels = []
    used = 0
    for link in sources[offset : offset + 32]:
        source = link.get("source")
        if (
            not isinstance(source, dict)
            or not isinstance(source.get("text"), str)
            or not link.get("id")
        ):
            raise ValueError(
                "A sketch label has incomplete metadata. Inspect the full sketch."
            )
        text = source["text"]
        label = {"id": link["id"]}
        if "at" in source:
            label["at"] = source["at"]
        if len(text) > 400:
            label.update(preview=text[:240], truncated=True, characters=len(text))
        else:
            label["text"] = text
        size = len(json.dumps(label))
        if size > 7500:
            raise ValueError(
                "A sketch label exceeds this view. Inspect the full sketch."
            )
        if used + size > 7500:
            break
        labels.append(label)
        used += size
    end = offset + len(labels)
    view = {
        "sketch": sketch.get("id"),
        "name": sketch.get("name"),
        "total_labels": len(sources),
        "offset": offset,
        "labels": labels,
        "edit_order": (
            "Only for a requested change, first run sketch.edit with this sketch's ID. "
            "Then use sketch.edit_text with link and text. Finish with sketch.finish. "
            "Skip edits during verification."
        ),
        "next_offset": end if end < len(sources) else None,
    }
    if automatic:
        view.update(
            geometry_omitted=True,
            total_curves=len(sketch["curves"])
            if isinstance(sketch.get("curves"), list)
            else None,
            details="Large sketch. Use label_offset for additional labels, curve_offset 0 for geometry or raw_sketch true for all data.",
        )
    return message(view)


def curve_page(reply, offset):
    """Summarise an existing inspection. An outline is a reference, never an edit selection."""
    if reply.get("isError"):
        return reply
    sketch = json.loads(reply["content"][0]["text"])
    curves, profiles = sketch.get("curves"), sketch.get("profiles")
    if not isinstance(curves, list) or not isinstance(profiles, list):
        raise TypeError("Inspect the full sketch for its curve and profile data.")
    if offset > len(curves):
        raise ValueError("curve_offset is past the end of the sketch curves.")
    if any(
        not isinstance(c, dict)
        or not c.get("id")
        or not c.get("type")
        or type(c.get("construction")) is not bool
        for c in curves
    ):
        raise ValueError("A curve has incomplete metadata. Inspect the full sketch.")
    largest = None
    outer = None
    if profiles and all(
        isinstance(p, dict) and number(p.get("area_mm2")) for p in profiles
    ):
        face = max(profiles, key=lambda p: p["area_mm2"])
        ids = face.get("curves")
        if isinstance(ids, list) and ids and all(isinstance(v, str) for v in ids):
            outer = set(ids)
            largest = {"area_mm2": face["area_mm2"]}
            if isinstance(face.get("hole_pieces"), list):
                largest["opening_count"] = len(face["hole_pieces"])
    rows = []
    used = 0
    for c in curves[offset : offset + 32]:
        item = {
            key: c[key]
            for key in (
                "id",
                "type",
                "construction",
                "start_at",
                "end_at",
                "center_at",
                "radius",
            )
            if key in c
        }
        if outer is not None:
            item["on_largest_outline"] = c["id"] in outer
        size = len(json.dumps(item))
        if size > 7100:
            raise ValueError("A curve exceeds this view. Inspect the full sketch.")
        if used + size > 7100:
            break
        used += size
        rows.append(item)
    end = offset + len(rows)
    result = {
        "sketch": sketch.get("id"),
        "name": sketch.get("name"),
        "profile_count": len(profiles),
        "largest_profile": largest,
        "total_curves": len(curves),
        "construction_count": sum(c["construction"] for c in curves),
        "offset": offset,
        "curves": rows,
        "next_offset": end if end < len(curves) else None,
    }
    if largest and largest.get("opening_count"):
        result["extrusion_hint"] = (
            "For one plate with these holes open, extrude only the material. Omit profiles for a single nested outline. "
            'Setting profiles to "all" fills the holes. Check net area times thickness against measure({}) and read plate_check.'
        )
    if outer is not None:
        result["page_lines_off_outline"] = [
            r["id"] for r in rows if r["type"] == "line" and not r["on_largest_outline"]
        ]
        if result["page_lines_off_outline"]:
            result["guide_hint"] = (
                "Check each candidate against the drawing. A line outside this profile may be real geometry. "
                "To convert only the requested guides, run sketch.edit on this sketch first, "
                "then sketch.construction with their curve IDs and value true, then sketch.finish."
            )
    links = sketch.get("links")
    if isinstance(links, list):
        count = sum(isinstance(x, dict) and x.get("kind") == "text" for x in links)
        if count:
            result["text_labels"] = count
            result["label_hint"] = (
                "These curves include letter outlines. To check or edit text, stop paging curves "
                "and call sketch.inspect with label_offset 0 instead of curve_offset."
            )
    return message(result)


def sketch_overview(reply):
    """Keep the design and counts if all-sketch output would swamp a model request."""
    if reply.get("isError"):
        return reply
    text = reply["content"][0]["text"]
    if len(text.encode("utf-8")) <= 32000:
        return reply
    data = json.loads(text)
    if not isinstance(data, dict) or not isinstance(data.get("sketches"), list):
        return reply
    ids = []
    for i, sketch in enumerate(data["sketches"]):
        if (
            not isinstance(sketch, dict)
            or "id" not in sketch
            or "error" in sketch
            or not isinstance(sketch.get("curves"), list)
        ):
            continue
        summary = {
            k: sketch[k]
            for k in (
                "id",
                "name",
                "visible",
                "plane",
                "status",
                "dof",
                "fully_constrained",
            )
            if k in sketch
        }
        for k in (
            "points",
            "curves",
            "constraints",
            "profiles",
            "links",
            "profiles_3d",
            "wires",
            "wire_constraints",
        ):
            if isinstance(sketch.get(k), list):
                summary[k] = len(sketch[k])
        if "links" in summary:
            summary["text_labels"] = sum(
                isinstance(a, dict) and a.get("kind") == "text" for a in sketch["links"]
            )
        ids.append(sketch["id"])
        data["sketches"][i] = summary
    if not ids:
        return reply
    data["sketches_summarized"] = ids
    data["sketch_details"] = (
        "The full sketch list exceeded 32,000 bytes. Counts are shown. "
        "Use execute sketch.inspect with params.sketch set to the name or ID. "
        "Add curve_offset 0 for profiles and lines or label_offset 0 for text. "
        "Use raw_sketch true for all geometry."
    )
    return message(data)


def sketch_view(call, name, args):
    """Accept a read filter in either common position. Strip it before forwarding."""
    keys = ("label_offset", "curve_offset", "raw_sketch")
    params = args.get("params")
    is_inspection = name == "execute" and args.get("command") == "sketch.inspect"
    where = [(args, k) for k in keys if k in args]
    if is_inspection and isinstance(params, dict):
        where.extend((params, k) for k in keys if k in params)
    if not where and not is_inspection:
        return None
    if not is_inspection:
        raise ValueError("Only execute sketch.inspect accepts a sketch view.")
    if len(where) > 1:
        raise ValueError("Specify label_offset, curve_offset or raw_sketch once.")
    if where:
        source, key = where[0]
        value = source[key]
        if source is args:
            args.pop(key)
        else:
            args["params"] = {k: v for k, v in params.items() if k != key}
        if key == "raw_sketch":
            if type(value) is not bool:
                raise ValueError("raw_sketch must be true or false.")
            if value:
                return call(name, **args)
        else:
            if type(value) is not int or value < 0:
                raise ValueError(f"{key} must be a nonnegative integer.")
            page = label_page if key == "label_offset" else curve_page
            return page(call(name, **args), value)

    # A single imported label can contain thousands of curves. Keep the
    # editable links together when a model asks to inspect such a sketch.
    reply = call(name, **args)
    if (
        auto_pages()
        and not reply.get("isError")
        and len(reply["content"][0]["text"].encode("utf-8")) > 32000
    ):
        return label_page(reply, 0, automatic=True)
    return reply


def auto_pages():
    return os.getenv("SOLIDCRAFT_MCP_COMPACT", "1").strip().lower() not in (
        "",
        "0",
        "off",
        "false",
        "no",
    )


def motor_summary(reply, args):
    """Identify the trial and count its warnings without re-encoding engine values."""
    params = args.get("params")
    supply = params.get("supply") if isinstance(params, dict) else None
    accepts = supply.get("accepts_regeneration") if isinstance(supply, dict) else None
    if type(accepts) is not bool or not isinstance(reply, dict) or reply.get("isError"):
        return reply
    content = reply.get("content")
    if not isinstance(content, list) or len(content) != 1:
        return reply
    part = content[0]
    if not isinstance(part, dict) or part.get("type") != "text":
        return reply
    text = part.get("text")
    if not isinstance(text, str):
        return reply
    try:
        result = json.loads(text)
    except (ValueError, RecursionError):
        return reply
    if (
        not isinstance(result, dict)
        or not isinstance(result.get("axes"), list)
        or not isinstance(result.get("supply"), dict)
        or type(result.get("feasible")) is not bool
        or not isinstance(result.get("warnings", []), list)
        or "warning_count" in result
        or "supply_accepts_regeneration" in result
    ):
        return reply
    fields = {
        "supply_accepts_regeneration": accepts,
        "warning_count": len(result.get("warnings", [])),
    }
    header = json.dumps(fields, separators=(",", ":"))[:-1] + ","
    return {**reply, "content": [{**part, "text": text.replace("{", header, 1)}]}


def body_size(reply):
    """Supply world-axis extents for one measured body. Leave engine values intact."""
    if not isinstance(reply, dict) or reply.get("isError"):
        return reply
    try:
        (part,) = reply["content"]
        text = part["text"]
        if part.get("type") != "text" or not isinstance(text, str):
            return reply
        data = json.loads(text)
        field = "bbox_size_mm_xyz"
        if (
            not isinstance(data, dict)
            or field in data
            or data.get("units", "mm") != "mm"
            or data.get("body_count", 1) != 1
            or not isinstance(data.get("bodies"), list)
        ):
            return reply
        (body,) = data["bodies"]
        if "volume_mm3" not in body:
            return reply
        bounds = body["bbox"]
        lo, hi = bounds["min"], bounds["max"]
        if not all(isinstance(p, list) and len(p) == 3 for p in (lo, hi)):
            return reply
        if any(type(x) not in (float, int) or not math.isfinite(x) for x in lo + hi):
            return reply
        # Subtract the decimal coordinates reported by the editor so 23.4 - 17.4
        # is presented as 6.0. Keep the original JSON tokens for downstream checks.
        from decimal import Decimal

        spans = [float(Decimal(str(b)) - Decimal(str(a))) for a, b in zip(lo, hi)]
        if any(x < 0 or not math.isfinite(x) for x in spans):
            return reply
        result = dict(reply)
        if "structuredContent" in reply:
            structured = reply["structuredContent"]
            if not isinstance(structured, dict) or structured.get("result") != data:
                return reply
            result["structuredContent"] = dict(structured, result={**data, field: spans})
        tail = json.dumps({field: spans}, separators=(",", ":"))[1:]
        before, _, whitespace = text.rpartition("}")
        result["content"] = [dict(part, text=before + "," + tail + whitespace)]
        return result
    except (ValueError, KeyError, TypeError, OverflowError, RecursionError):
        return reply


def dispatch(call, name, arguments=None, **metadata):
    if arguments is not None and not isinstance(arguments, dict):
        raise ValueError("Provide an object with tool arguments.")
    args = dict(arguments or {})
    reply = sketch_view(call, name, args)
    if reply is not None:
        return reply
    if name == "import_dxf":
        return import_dxf(call, **args)
    if name == "create_part":
        return create(call, **args)
    if name not in TOOLS:
        raise ValueError("Unavailable in compact mode. Restart with --full-tools.")
    if name == "inspect_design":
        # Some clients send an empty optional field for the current design.
        # Never fall back to the active document for an edit or an unknown ID.
        if args.get("document") == "":
            del args["document"]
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
    if (
        name == "inspect_design"
        and auto_pages()
        and (args.get("sketches") is True or args.get("sketches") in ("all", "full"))
    ):
        reply = sketch_overview(reply)
    if name == "inspect_design" and auto_pages():
        return body_size(reply)
    if name == "measure" and auto_pages() and not args.get("items"):
        from solid_plates import describe

        return body_size(describe(call, args, reply))
    if name == "execute" and args.get("command") == "motion.motor_check":
        return motor_summary(reply, args)
    if name == "execute" and args.get("command") == "inspect.section.measure":
        from solid_sections import describe

        return describe(call, args, reply)
    return reply
