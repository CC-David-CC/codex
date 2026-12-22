"""Compact stdio MCP adapter for the bundled WordCraft CLI."""

import json
import sys
from pathlib import Path

VISIBLE = {
    "new_document",
    "list_documents",
    "open_document",
    "save_document",
    "type_text",
    "inspect_document",
    "select_text",
    "render_page",
    "list_commands",
    "execute",
}
STYLES = ["Title", "Subtitle", "Heading 1", "Heading 2", "Heading 3", "Normal"]
ALIGN = ["left", "center", "right", "justify"]
GUIDE = (
    "For new documents prefer create_document with all paragraphs in one call. "
    "Use the returned document id. Inspect before editing. "
    "Keep body text Normal. Verify with inspect_document and render_page. "
    "On stale selection read again and reselect. Never blindly repeat toggles."
)
FORMAT = {
    "name": "format_paragraphs",
    "description": "Set style or alignment on body paragraphs by index.",
    "inputSchema": {
        "type": "object",
        "required": ["doc", "paragraphs"],
        "additionalProperties": False,
        "properties": {
            "doc": {"type": "integer", "minimum": 0},
            "paragraphs": {
                "type": "array",
                "minItems": 1,
                "maxItems": 100,
                "items": {
                    "type": "object",
                    "required": ["index"],
                    "additionalProperties": False,
                    "properties": {
                        "index": {"type": "integer", "minimum": 0},
                        "style": {"type": "string", "enum": STYLES},
                        "align": {"type": "string", "enum": ALIGN},
                    },
                },
            },
        },
    },
}


CREATE = {
    "name": "create_document",
    "description": "Preferred for new documents. Create a blank document and write all styled paragraphs in one call. "
    "Inspect, render and save_document separately.",
    "inputSchema": {
        "type": "object",
        "required": ["paragraphs"],
        "additionalProperties": False,
        "properties": {
            "paragraphs": {
                "type": "array",
                "minItems": 1,
                "maxItems": 100,
                "items": {
                    "type": "object",
                    "required": ["text"],
                    "additionalProperties": False,
                    "properties": {
                        "text": {"type": "string"},
                        "style": {"type": "string", "enum": STYLES},
                        "align": {"type": "string", "enum": ALIGN},
                    },
                },
            }
        },
    },
}


def create(call, paragraphs):
    if not isinstance(paragraphs, list) or not 1 <= len(paragraphs) <= 100:
        raise ValueError("Supply 1–100 paragraphs.")
    changes = []
    for i, row in enumerate(paragraphs):
        if (
            not isinstance(row, dict)
            or set(row) - {"style", "text", "align"}
            or not isinstance(row.get("text"), str)
            or "\n" in row["text"]
            or "\r" in row["text"]
            or row.get("style", "Normal") not in STYLES
            or row.get("align", "left") not in ALIGN
        ):
            raise ValueError(
                "Use one line of text per paragraph and a supported style and alignment."
            )
        if len(row) > 1:
            changes.append(
                dict(index=i, **{k: v for k, v in row.items() if k != "text"})
            )
    doc = unpack(call("new_document"))["id"]
    try:
        unpack(
            call(
                "type_text",
                doc=doc,
                text="\n".join(r["text"] for r in paragraphs),
                paragraphs=True,
            )
        )
        if changes:
            format_blocks(call, doc, changes)
    except ValueError as e:
        raise ValueError(
            f"Document {doc} created. Inspect it before retrying. {e}"
        ) from e
    return message({"doc": doc, "paragraphs": len(paragraphs), "saved": False})


def compact(tools):
    result = []
    for t in tools:
        name = t["name"]
        if name not in VISIBLE:
            continue
        schema = t["inputSchema"]
        if name == "inspect_document":
            t["description"] = (
                "Read blocks with text, index, style and list info. Use full=true for all properties."
            )
            schema["properties"]["full"] = {"type": "boolean", "default": False}
        elif name == "type_text":
            t["description"] = (
                "Prefer create_document for new drafts. Type at caret, replacing selection. Consecutive calls join text. Each newline starts a paragraph unless paragraphs=false."
            )
            schema["properties"]["paragraphs"]["default"] = True
        elif name == "list_commands":
            schema["required"] = ["query"]
            t["description"] = (
                "Find exact advanced command ids and parameters by keyword."
            )
        elif name == "execute":
            t["description"] = (
                "Advanced edits only. Look up exact command and params with list_commands first. Prefer format_paragraphs."
            )
        result.append(t)
    return [CREATE, FORMAT] + result


def message(value, error=False):
    return {
        "content": [
            {
                "type": "text",
                "text": json.dumps(value, ensure_ascii=False, separators=(",", ":")),
            }
        ],
        "isError": error,
    }


def unpack(result):
    s = result["content"][0]["text"]
    if result.get("isError"):
        raise ValueError(s)
    return json.loads(s)


def format_blocks(call, doc, paragraphs):
    if (
        type(doc) is not int
        or doc < 0
        or not isinstance(paragraphs, list)
        or not 1 <= len(paragraphs) <= 100
    ):
        raise ValueError("Provide doc and 1–100 paragraphs.")

    def read():
        return {
            b["index"]: b
            for b in unpack(call("inspect_document", doc=doc))["blocks"]
            if b["type"] == "paragraph"
        }

    before = read()
    seen = set()
    commands = []
    for row in paragraphs:
        i = row["index"]
        if (
            type(i) is not int
            or i not in before
            or i in seen
            or len(row) < 2
            or set(row) - {"index", "style", "align"}
            or ("style" in row and row["style"] not in STYLES)
            or ("align" in row and row["align"] not in ALIGN)
        ):
            raise ValueError(
                "Invalid or duplicate paragraph, style or alignment. Inspect again."
            )
        seen.add(i)
        commands.append(
            {
                "command": "caret.set",
                "params": {"pos": {"story": "body", "path": [i], "off": 0}},
            }
        )
        if "style" in row:
            commands.append(
                {"command": "para.style", "params": {"style": row["style"]}}
            )
        if "align" in row:
            commands.append(
                {"command": "para.align", "params": {"value": row["align"]}}
            )
    results = unpack(call("batch", doc=doc, commands=commands))
    for step in results:
        if not step.get("ok"):
            raise ValueError(
                f"Partial edit possible. Inspect again. {step.get('error')}"
            )
    after = read()
    for row in paragraphs:
        i = row["index"]
        b = after[i]
        if (
            before[i]["text"] != b["text"]
            or (
                "style" in row
                and b.get("style", "").replace(" ", "") != row["style"].replace(" ", "")
            )
            or (
                "align" in row
                and b.get("props", {}).get("align", "left") != row["align"]
            )
        ):
            raise ValueError(
                f"Could not verify paragraph {i}. Inspect before further edits."
            )
    return message({"doc": doc, "verified": sorted(seen)})


def dispatch(call, name, arguments=None, **metadata):
    args = dict(arguments or {})
    if name == "create_document":
        return create(call, **args)
    if name == "format_paragraphs":
        return format_blocks(call, **args)
    if name not in VISIBLE:
        raise ValueError("Unavailable in compact mode. Restart with --full-tools.")
    if name in ("save_document", "open_document") and args.get("path"):
        flag = (
            "--automation-write-root"
            if name == "save_document"
            else "--automation-read-root"
        )
        root = Path(sys.argv[sys.argv.index(flag) + 1])
        args["path"] = str(root / args["path"])
    if name == "type_text":
        args.setdefault("paragraphs", True)
    if name == "list_commands" and not args.get("query", "").strip():
        raise ValueError("Give a search keyword, e.g. bold.")
    if name == "inspect_document" and not args.pop("full", False):
        state = unpack(call(name, **args))
        keys = ("index", "type", "text", "style", "list", "props")
        return message(
            {
                "pages": state.get("pages"),
                "blocks": [{k: b[k] for k in keys if k in b} for b in state["blocks"]],
            }
        )
    return call(name, **args)
