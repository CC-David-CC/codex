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
    "cadcraft": """When the request is PDF to a new editable 2D drawing, call cadcraft tools in this order. Keep existing drawings intact. Never erase objects to start over. Avoid command_line.
1. inspect_drawing({}) then ALWAYS call new_drawing({"metric":true}) for metric conversion, even if the initial document looks blank. Drawing1 defaults to inches. Wait for the new tab. Check execute({"command":"getvar","params":{"name":"INSUNITS"}}) returns 4 for millimetres. Only use metric false and units 1 for an inch drawing. If explicitly adding to an existing drawing, keep its units instead.
2. Use execute({"command":"pdfimport","params":{"path":"Plan.pdf","page":1,"scale":2,"text":true,"fills":true,"lineweights":true}}). Use the supplied filename, 1-based page and correct scale. For a sheet plotted 1:N in the matching units use scale N for full size. Thus 1:2 needs scale 2, 1:1 needs scale 1. Do not assume a scale from a label if it is ambiguous. Check the import result and retain its warnings. For an image-only scan with no vectors, stop and report that tracing and text recognition may be needed. Never fabricate geometry or save an empty conversion.
3. Verify actual geometry with query_entities({"type":"Polyline","brief":true}) or Line and execute({"command":"list","params":{"handles":["ID"]}}) using the real handle. Subtract the outline's minimum X from maximum X and likewise for Y. Verify BOTH numbers and units. A dimension label, page bounds or aspect ratio cannot verify size. Keep any requested label edits precise with find_text({"contains":"old label"}) then execute({"command":"textedit","params":{"handle":"ID","text":"new label"}}).
4. Save to the requested new path. Reopen with open and repeat the geometry and text checks. State the measured size and any actual warnings, including font changes. Do not render or make extra files unless requested.""",
    "wordcraft": "For this compact menu, prefer create_document when creating a document. Use the available tools for folder and document checks.",
    "deckcraft": "This compact menu uses create_presentation for a new deck. Activate a slide with go_to_slide before editing its content.",
    "solidcraft": "When the request is only to measure, avoid edits and history changes. For a section use execute inspect.section.measure and check unmeasured. When bodies are omitted, name them and report area_mm2 as a subtotal. Report independent_check.estimated_sum_mm2 separately as an estimate only if provided. Otherwise state that the full total is unknown. For a saved render, check render.settings.get with the requested name. Pass that exact setup to both render.preflight and render.start. Use render.status and render.export on the same job. A screenshot is a new image and can overwrite the actual render.",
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
