"""Load only the public worked examples shipped with this desktop release."""

import hashlib
import json
import os
import sys
import tempfile
import tomllib
from pathlib import Path

HERE = Path(__file__).resolve().parent
SITE = (
    HERE / "manager" if (HERE / "manager").is_dir() else HERE.parent / "build/manager"
)
# The release contains only reviewed UTF-8 guides. Settings files can select an
# ID but cannot introduce text or supply a path to an instruction file.
RECORDS_SHA256 = "04f13ba37e5df907b0cb31e3af8709dd1dd07b556bc64c88758449ddb931c6d1"
MAX_PROFILE_BYTES = 32768
MAX_GUIDE_BYTES = 16384
NATIVE_HINTS = {
    "cadcraft": """PDF conversion procedure for CADCraft

Apply these instructions only when importing a PDF. The worked example above is unrelated. Use the user's file name directly. No file search, command_line or placeholder geometry.
1. For a new metric drawing, call inspect_drawing({}) then new_drawing({"metric":true}) even if the app looks blank. Check execute({"command":"getvar","params":{"name":"INSUNITS"}}) returns 4 for millimetres. For an inch drawing use metric false and units 1. If adding to an existing drawing, preserve its units and contents.
2. Import once via execute({"command":"pdfimport","params":{"path":"Plan.pdf","page":1,"scale":1,"text":true,"fills":true,"lineweights":true}}). Use the requested path and 1-based page. Paper size or no user-supplied scale means scale 1, uncalibrated. Never reimport or resize to match printed labels. For a user-specified plot ratio 1:N, restore actual size with scale N unless the user wants paper size. A 1:2 plot needs "scale":2 (double paper size). A 1:5 plot needs "scale":5. Keep a 1:1 sheet at scale 1. Check the scale value before saving. Report warnings and substituted fonts. For an image-only scan, stop without saving. Explain tracing and text recognition.
3. Use query_entities({"type":"Polyline","brief":true}) to inspect vertices. For a rectangular outline use execute({"command":"dist","params":{"p1":[x1,y1],"p2":[x2,y2]}}) with two actual opposite corners. The measured width and height are absolute dx and dy. Never report the diagonal as a side. Report printed dimensions separately. Do not calculate diameters from text, area or perimeter. When requested, change a label with find_text({"contains":"old label"}) then execute({"command":"textedit","params":{"handle":"ID","text":"new label"}}).
4. Save the new drawing once. Reopen it with open, check counts, geometry and editable text. Preserve the PDF. Unless the user gave a scale, finish by reporting measured paper dimensions as uncalibrated, even if a printed label differs. No rescaling, extra files or renders.""",
    "wordcraft": "For this compact menu, prefer create_document when creating a document. Use the available tools for folder and document checks.",
    "deckcraft": "This compact menu uses create_presentation for a new deck. Activate a slide with go_to_slide before editing its content.",
    "solidcraft": """Choose the workflow from the input file. For an existing .sc design, use open on that file, then edit the opened design. To keep the original, save to a new path. This is Save As. One design is enough. Never import an .sc as DXF or create a blank design to hold the same file. For an existing .dxf drawing, start with import_dxf {"path":"Plan.dxf"}. Substitute the actual path. This starts the design, separates the linework and editable labels, and returns both sketch IDs. Skip new_design and sketch.create. Report import warnings.
For either workflow, read profiles and curve IDs with execute {"command":"sketch.inspect","params":{"sketch":"Drawing"},"curve_offset":0}. Read text and link IDs with execute {"command":"sketch.inspect","params":{"sketch":"Text"},"label_offset":0}. Replace both sketch names as needed. Continue at next_offset until null. Avoid full glyph outlines. To revise text, run sketch.edit on its sketch, sketch.edit_text with {"link":"actual ID","text":"requested words"}, then sketch.finish.
For a simple plate, check page_lines_off_outline against the requested guide lines, including dividers and dimension marks. Verify every ID and count before editing. Use sketch.edit, sketch.construction with {"curves":["actual IDs"],"value":true}, then sketch.finish. Keep the circular arcs. Check construction_count, profile_count and largest_profile. Its area_mm2 is already net of holes. For a new plate body, extrude the material profile in the existing design, using a point safely inside it and outside the holes. Use the requested thickness.
Save the requested output once, reopen that path and use only read-only checks. For sketches, verify the saved labels and curves. For a part, call measure again after open. Stop after verification. Never save a blank tab over another design.
When the request is only to measure, avoid edits and history changes. For a section use execute inspect.section.measure and check unmeasured. When bodies are omitted, name them and report area_mm2 as a subtotal. Report independent_check.estimated_sum_mm2 separately as an estimate only if provided. Otherwise state that the full total is unknown. For a saved render, check render.settings.get with the requested name. Pass that exact setup to both render.preflight and render.start. Use render.status and render.export on the same job. A screenshot is a new image and can overwrite the actual render.""",
}


def config_path():
    base = Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config")
    return base / "qcodex/craft-guides.json"


def catalog():
    data = (SITE / "records.json").read_bytes()
    if hashlib.sha256(data).hexdigest() != RECORDS_SHA256:
        raise ValueError("The guide catalog does not match this release")
    result = {}
    for item in json.loads(data)["profiles"]:
        text = item["guide"].encode()
        if (
            len(text) != item["bytes"]
            or len(text) > MAX_GUIDE_BYTES
            or hashlib.sha256(text).hexdigest() != item["sha256"]
        ):
            raise ValueError("Guide digest mismatch")
        result[item["id"]] = item
    return result


def reference(item):
    return {k: item[k] for k in ("id", "release", "sha256")}


def defaults(items):
    return {
        "schema": 1,
        "selection": {
            item["app"]: reference(item)
            for name, item in items.items()
            if name.endswith(".starter")
        },
    }


def distinct(pairs):
    obj = dict(pairs)
    if len(obj) != len(pairs):
        raise ValueError("Duplicate settings")
    return obj


def validate(data, items):
    if len(data) > MAX_PROFILE_BYTES:
        raise ValueError("Guide profile is too large")
    try:
        profile = json.loads(data, object_pairs_hook=distinct)
    except (RecursionError, UnicodeError, json.JSONDecodeError) as exc:
        raise ValueError("Invalid guide profile") from exc
    if (
        type(profile) is not dict
        or set(profile) != {"schema", "selection"}
        or type(profile["schema"]) is not int
        or profile["schema"] != 1
        or type(profile["selection"]) is not dict
        or profile["selection"].keys() != defaults(items)["selection"].keys()
    ):
        raise ValueError("Choose a profile exported from this version of the library")
    for app, choice in profile["selection"].items():
        if choice is None:
            continue
        entry = (
            items.get(choice["id"])
            if type(choice) is dict and type(choice.get("id")) is str
            else None
        )
        if entry is None or entry["app"] != app or choice != reference(entry):
            raise ValueError(f"Choose the current guide version for {app}")
    return profile


def read_profile(path, items):
    with path.open("rb") as stream:
        return validate(stream.read(MAX_PROFILE_BYTES + 1), items)


def load(items):
    try:
        return read_profile(config_path(), items)
    except FileNotFoundError:
        return defaults(items)


def save(data, items):
    profile = validate(data, items)
    target = config_path()
    target.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    temp = None
    try:
        with tempfile.NamedTemporaryFile(dir=target.parent, delete=False) as f:
            temp = Path(f.name)
            f.write((json.dumps(profile, indent=2) + "\n").encode())
            f.flush()
            os.fsync(f.fileno())
        os.replace(temp, target)
    finally:
        if temp is not None:
            temp.unlink(missing_ok=True)


def custom_instructions(argv):
    if any(
        "developer_instructions" in value or "model_instructions_file" in value
        for value in argv
    ):
        return True
    base = Path(os.environ.get("XDG_DATA_HOME") or Path.home() / ".local/share")
    files = {base / "qcodex/codex-home/config.toml"}
    if os.environ.get("CODEX_HOME"):
        files.add(Path(os.environ["CODEX_HOME"]) / "config.toml")
    for path in files:
        if not path.exists():
            continue
        with path.open("rb") as stream:
            settings = tomllib.load(stream)
        profiles = settings.get("profiles", {})
        if not isinstance(profiles, dict):
            return True
        for section in (settings, *profiles.values()):
            if isinstance(section, dict) and (
                "developer_instructions" in section
                or "model_instructions_file" in section
            ):
                return True
    return False


def launch_options(server, argv):
    """Called only for a single Craft app with workflow examples enabled."""
    if (
        not server.endswith("craft")
        or argv
        and argv[0]
        in {
            "mcp",
            "mcp-server",
            "doctor",
            "features",
            "login",
            "logout",
            "resume",
            "fork",
            "help",
            "--help",
            "--version",
            "-h",
            "completion",
        }
    ):
        return []
    override = os.environ.get("QCODEX_GUIDE")
    if override == "off":
        return []
    try:
        if custom_instructions(argv):
            return []
        items = catalog()
        starters = {x["app"].lower(): x["app"] for x in items.values()}
        if server not in starters:
            return []
        app = starters[server]
        if override:
            if override not in items or items[override]["app"] != app:
                raise ValueError(f"The selected guide is unavailable for {app}")
            record = items[override]
        else:
            selected = load(items)["selection"][app]
            if selected is None:
                return []
            record = items[selected["id"]]
    except (OSError, ValueError, KeyError) as exc:
        print(f"QCodex skipped the optional guide. {exc}", file=sys.stderr)
        return []
    text = record["guide"]
    if server in NATIVE_HINTS:
        text += "\n" + NATIVE_HINTS[server]
    return ["-c", "developer_instructions=" + json.dumps(text, ensure_ascii=False)]
