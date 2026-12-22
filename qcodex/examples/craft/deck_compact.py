"""DeckCraft stdio adapter for editable presentation drafts."""

import json
from pathlib import Path

VISIBLE = {
    "open_presentation",
    "save_presentation",
    "export",
    "inspect_document",
    "inspect_slide",
    "render_slide",
    "go_to_slide",
    "set_text",
    "add_slide",
    "list_commands",
    "run_command",
    "agent_folders",
}
GUIDE = (
    "For a cover plus content use create_presentation. For one custom slide start with file.new blank=true and add_slide. Supply one entry "
    "per content slide. Inspect and render before saving. Indices start at zero. "
    "Before editing slide content always go_to_slide(index), even for slide 0. inspect_slide does not activate. Shape IDs are local to the active slide. Use set_text for corrections. Look up advanced commands before using them."
)
PALETTES = {
    "ocean": ("#102F40", "#007B76", "#85E5CF", "#F4F8F6"),
    "plum": ("#321D41", "#853755", "#FFBE94", "#FCF6F2"),
    "ink": ("#172344", "#3757B8", "#B6CDFF", "#F5F7FF"),
}


def line(limit):
    return {"type": "string", "minLength": 1, "maxLength": limit}


SLIDE = {
    "type": "object",
    "additionalProperties": False,
    "required": ["title", "points"],
    "properties": {
        "title": line(55),
        "points": {"type": "array", "minItems": 1, "maxItems": 5, "items": line(90)},
    },
}
CREATE = {
    "name": "create_presentation",
    "description": (
        "Create an editable widescreen deck with a designed cover and numbered content slides. "
        "For five slides give four content slides. For a single custom slide see add_slide. "
        "Save separately with save_presentation."
    ),
    "inputSchema": {
        "type": "object",
        "additionalProperties": False,
        "required": ["title", "slides"],
        "properties": {
            "title": line(60),
            "subtitle": line(100),
            "theme": {"type": "string", "enum": list(PALETTES)},
            "slides": {"type": "array", "maxItems": 24, "items": SLIDE},
        },
    },
}


def compact(tools):
    menu = [CREATE]
    for t in tools:
        if t["name"] not in VISIBLE:
            continue
        if t["name"] == "add_slide":
            t["description"] += (
                " Inserts after the active slide. To append, first go_to_slide(last index). Body needs titleAndContent."
            )
        if t["name"] == "list_commands":
            t["inputSchema"]["required"] = ["filter"]
        if t["name"] in ("inspect_slide", "inspect_document"):
            t["inputSchema"]["properties"]["full"] = {
                "type": "boolean",
                "default": False,
            }
            t["description"] = (
                "Read concise presentation or slide state. Pass full=true for all details."
            )
        if t["name"] == "run_command":
            t["description"] = (
                "For advanced edits only. Use list_commands with a filter for exact ids and params."
            )
        if t["name"] == "inspect_slide":
            t["description"] += " Reading does not activate the slide."
        if t["name"] in ("set_text", "run_command"):
            t["description"] += (
                " Before editing shapes, call go_to_slide with the target index, including 0."
            )
        menu.append(t)
    return menu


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


def read(call, name, **params):
    r = call(name, **params)
    text = r["content"][0]["text"]
    if r.get("isError"):
        raise ValueError(text)
    return json.loads(text)


def check(s, limit):
    if (
        not isinstance(s, str)
        or not s.strip()
        or len(s) > limit
        or len(s.splitlines()) != 1
    ):
        raise ValueError(f"Provide one nonempty line up to {limit} characters.")


def create(call, title, slides, subtitle=None, theme="ocean"):
    check(title, 60)
    if subtitle is not None:
        check(subtitle, 100)
    if theme not in PALETTES or not isinstance(slides, list) or len(slides) > 24:
        raise ValueError("Use ocean, plum or ink and at most 24 content slides.")
    for s in slides:
        if (
            set(s) != {"title", "points"}
            or not isinstance(s["points"], list)
            or not 1 <= len(s["points"]) <= 5
        ):
            raise ValueError("Each slide requires a title and 1–5 concise points.")
        check(s["title"], 55)
        for point in s["points"]:
            check(point, 90)

    dark, accent, light, paper = PALETTES[theme]

    def text(x, y, w, string, size, color):
        read(call, "add_text_box", x=x, y=y, w=w, text=string, size=size, color=color)

    def shape(x, y, w, h, color, preset="rect"):
        read(
            call,
            "add_shape",
            preset=preset,
            x=x,
            y=y,
            w=w,
            h=h,
            fill=color,
            line="none",
        )

    def start(bg):
        read(call, "add_slide", layout="blank")
        read(call, "run_command", command="design.background", params={"color": bg})

    doc = read(call, "new_presentation", blank=True)["documentId"]
    try:
        start(dark)
        shape(60, 77, 82, 6, light)
        for i in range(3):
            shape(635, 65 + i * 122, 246, 246, [accent, light, paper][i], "ellipse")
            shape(625, 187 + i * 122, 270, min(132, 353 - i * 122), dark)
        text(52, 125, 555, title, 51 if len(title) <= 30 else 35, paper)
        if subtitle:
            text(54, 360, 530, subtitle, 20, light)
        for i, s in enumerate(slides, 1):
            state = read(call, "inspect_document")
            if (
                state["documentId"] != doc
                or len(state["slides"]) != i
                or state["selection"]["slide"] != i - 1
            ):
                raise ValueError("Active deck or slide changed.")
            start(paper)
            shape(0, 0, 14, 540, accent)
            text(52, 42, 845, s["title"], 36 if len(s["title"]) <= 36 else 25, dark)
            shape(60, 119, 838, 2, accent)
            points = s["points"]
            step = 330 / len(points)
            for k, point in enumerate(points):
                y = 137 + (k + 0.5) * step - 20
                text(52, y, 70, f"{k + 1:02}", 20, accent)
                text(128, y, 775, point, 22 if len(points) < 5 else 19, dark)
            text(52, 484, 730, title, 12, accent)
            text(809, 484, 115, f"{i + 1:02}  /  {len(slides) + 1:02}", 12, accent)
        state = read(call, "inspect_document")
        if state["documentId"] != doc or len(state["slides"]) != len(slides) + 1:
            raise ValueError("Unexpected slide count or active deck.")
    except ValueError as e:
        raise ValueError(
            f"Deck {doc} may be incomplete. Inspect before retrying. {e}"
        ) from e
    return message({"documentId": doc, "slides": len(slides) + 1, "saved": False})


def session_dispatch():
    """Keep the intended text-edit slide local to this MCP connection."""
    target = None

    def checked(call, name, arguments=None, **metadata):
        nonlocal target
        args = arguments or {}
        command = args.get("command", "") if name == "run_command" else ""
        if target is not None and (name == "set_text" or command == "text.set"):
            active = read(call, "inspect_document")["selection"]["slide"]
            if active != target:
                raise ValueError(
                    f"No text changed. Active slide is {active}, last target was {target}. "
                    f"Call go_to_slide(index={target}) for that slide or activate your "
                    "intended slide, then inspect its shape ID before editing."
                )
        result = dispatch(call, name, arguments, **metadata)
        if not result.get("isError"):
            if name in ("inspect_slide", "go_to_slide", "add_slide"):
                target = json.loads(result["content"][0]["text"]).get("index")
            elif name in (
                "create_presentation",
                "open_presentation",
            ) or command.startswith(("slide.", "file.")):
                target = None
        return result

    return checked


def dispatch(call, name, arguments=None, **metadata):
    args = dict(arguments or {})
    if name == "render_slide" and "index" in args and "slide" not in args:
        args["slide"] = args.pop("index")
    if name == "create_presentation":
        return create(call, **args)
    if name not in VISIBLE:
        raise ValueError("Unavailable in compact mode. Restart with --full-tools.")
    if name == "list_commands" and not args.get("filter", "").strip():
        raise ValueError("Provide a command filter.")
    if (
        name in ("save_presentation", "open_presentation", "export")
        and args.get("path")
        and not Path(args["path"]).is_absolute()
    ):
        folder = "read_folder" if name == "open_presentation" else "write_folder"
        base = read(call, "agent_folders").get(folder)
        if base:
            args["path"] = str(Path(base) / args["path"])
    if name in ("inspect_document", "inspect_slide") and not args.pop("full", False):
        data = read(call, name, **args)
        if name == "inspect_slide":
            return message(
                {
                    k: data[k]
                    for k in ("index", "background", "shapes", "notes")
                    if k in data
                }
            )
        return message(
            {k: data[k] for k in ("documentId", "path", "dirty", "slideSize", "slides")}
        )
    return call(name, **args)
