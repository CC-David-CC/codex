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
CHECKED_PDF_WORKSHOPS = (
    "da8617a557acc62319b3771b190762460cdf3ad20cb77a985d80bbff4f85c239"
)
MAX_PROFILE_BYTES = 32768
MAX_GUIDE_BYTES = 16384

# Workshop guides are complete model instructions. Keep their release and
# fingerprints independent of the historical starter and cache measurements.
WORKSHOP_GUIDES = {
    "solidcraft.prism": (
        "Prism · Motor and fit",
        "0.79.0",
        "058ae9cc3f23aacba9b0e3b9fa2ae43af78036d9d2bc5c2fe6294eb5f49d15ae",
    ),
    "solidcraft.meridian": (
        "Meridian · Polar coordinates",
        "0.78.0",
        "aba50241cddecacb2565623f715b9b651e172a423587a4bf354eb5ca205243db",
    ),
    "solidcraft.cove": (
        "Cove · Sheet metal",
        "0.78.0",
        "a70f7a7b81c239b680358229bf63fc9d8978c7ceff30fdafef7437e642aed513",
    ),
    "solidcraft.atlas": (
        "Atlas · Drawer assembly",
        "0.78.0",
        "ca20c40999a4b0cc1f3ac9d6ebd6d8e63bddab89a878b99fdd6b19c072f04ada",
    ),
}


def workshop_profile(name, text):
    title, release, digest = WORKSHOP_GUIDES[name]
    if len(text) > MAX_GUIDE_BYTES or hashlib.sha256(text).hexdigest() != digest:
        raise ValueError(f"The {name} guide does not match this release")
    return {
        "id": name,
        "title": title,
        "app": "SolidCraft",
        "platform": "Ubuntu",
        "release": release,
        "guide": text.decode("utf-8"),
        "sha256": digest,
        "bytes": len(text),
    }


# The public manager exports NATIVE_HINTS with its release checksums. Keep
# launcher-specific advice separate from those records and full workshops.
# List the tools used by each desktop exercise in both editor modes.
# GridCraft also checks the workbook identity before and after saving.
STARTER_TOOLS = {
    "wordcraft": "create_document, inspect_document, save_document, render_page, open_document",
    "deckcraft": (
        "create_presentation, inspect_document, save_presentation, render_slide, "
        "open_presentation, go_to_slide, inspect_slide"
    ),
    "gridcraft": (
        "agent_folders, new_workbook, list_windows, write_range, get_cell, "
        "save_workbook, open_workbook, inspect_workbook"
    ),
    "pdfcraft": "doc_open, tool_call, doc_inspect, text_extract",
    "photocraft": "agent_folders, doc_open, command_run, doc_export, doc_save, doc_inspect",
}

STARTER_TIPS = {
    "wordcraft": (
        "For a new document, create_document accepts the requested paragraphs in order with their styles. "
        "Use the returned document ID. In an existing document, check the selected range and occurrence "
        "before editing. Keep the other occurrences intact. Verify the text and styles after saving."
    ),
    "soundcraft": (
        "For an empty session, use new_session once. Send track.new separately for each requested track. "
        "Use the actual track names in order and check all of them with inspect_session after reopening."
    ),
    "gridcraft": (
        "Honor an explicit target. For a new blank workbook call new_workbook({}). For a new or opened file, keep "
        "the returned doc as an integer. If the reply gives only an index, call list_windows immediately and match "
        "the index and title when given. Take doc from the matching row. IDs can differ, so never use index as an ID. "
        "Focus can move. Pass the same doc to edits, reads and save_workbook. Confirm the formula and total with "
        "get_cell before saving. Stop if a target is unclear or the result is wrong. After open_workbook, verify "
        "the workbook ID and path. If alreadyOpen is true you checked the open workbook. Only a fresh read can "
        "confirm the saved bytes."
    ),
    "photocraft": (
        "Choose the axis from the request. image.imageRotation.flipCanvasVertical swaps top and bottom. "
        "image.imageRotation.flipCanvasHorizontal swaps left and right. Check the exported preview against "
        "the requested direction and keep the original image intact."
    ),
    "anicraft": (
        "Use the requested fps both when creating the file and when setting the stage. For a motion tween "
        "include the shape, timeline extension, tween and motion key. A new timeline starts with one frame. "
        "For 96 frames insert 95 more at frame 0. Use the requested frame count minus one for the last frame "
        "index. Call anicraft_render on that frame when requested. Verify length, fps and motion after reopening."
    ),
    "designcraft": (
        "For a new invitation, start with new_document. Use one six-command batch. Create a text frame "
        "for both lines, select the entire story, apply the SUBTITLE size to both lines with type.char "
        '(e.g. {"attrs":{"size":26}}), center both with type.para, select only the title, then use '
        'type.char for its size and weight (e.g. {"attrs":{"size":60,"fontStyle":"Bold"}}). '
        'Use the requested sizes. Use "$0.story" in both text.select calls. Count UTF-8 bytes, including '
        "the newline for the whole story and excluding it for the title. Check both sets of attributes and "
        "the completed count. Inspect a partial batch before retrying. Call render_page with page 0 to check "
        "the two centered lines. After reopening, use inspect_document and get_story to verify the text. "
        "The story text alone cannot confirm the font sizes."
    ),
    "materialcraft": (
        "For a fresh material use graph_new with newPackage true and omit document. Set size and height "
        "to the requested values. Verify both dimensions. Use the integer source ID in an object. "
        'If node_add returns {"id":13}, pass "connectFrom":{"node":13} on the next node. '
        "This already connects the input. Check the graph, source, output port, destination and input "
        "with session_inspect after reopening."
    ),
    "texturecraft": (
        "Use the requested texture resolution for project_new. Brush coordinates are in viewport pixels. "
        "For a short teal stroke across a new sphere's center, pass these paint_stroke fields together "
        'with the requested color and brush settings. Example for a 480 by 360 view, center (240,180)\n'
        '{"viewport":[480,360],"points":[[184,180],[212,180],[240,180],[268,180],[296,180]],'
        '"color":"#008080","hardness":50,"roughness":0.4,"size":16}\n'
        "Zero stamps means no mark was made. Check the view before retrying. After reopening in the linked "
        'window use viewport_screenshot with {"view":"3d"} to check the mark on both sides of the center. '
        "Reserve viewport_render for headless use."
    ),
    "effectcraft": (
        "Set the requested title directly in layer.newText once. Reuse that layer ID in add_keyframe "
        "for both position keys. If a call fails, inspect the existing layers before retrying. "
        "Check the preview when the title should be visible. Verify the layer count, title and keys after reopening."
    ),
    "deckcraft": (
        "For a new deck, create_presentation creates the cover from title. Put only the remaining slides "
        "in slides. Check the slide count. A Blank layout or empty title can still have text. Inspect the "
        "target with inspect_slide using its zero-based index. Match the existing text to its shape ID. "
        "Use go_to_slide with that index before set_text with the ID and requested wording. "
        "Preserve other labels and the footer. Reopen and inspect the edited slide."
    ),
    "solidcraft": (
        "For a new rectangular plate, use the requested dimensions for the rectangle. Calculate the expected "
        "volume of a plain plate from its length, width and thickness. Compare the measured bounding box and "
        "volume_mm3 before saving each result.\n\n"
        "Reviewing existing designs for warnings or compatibility\n"
        "1. For each file read open's warnings and keep its document_id. Call "
        "inspect_design({\"document\":\"ID\",\"timeline\":\"summary\",\"sketches\":false}) "
        "with that ID. Match the returned path to the file. Read timeline warnings even when "
        "errors is zero. Follow any continuation for the same document.\n"
        "2. Those two results usually suffice. If a detail is missing, use execute with that same "
        "document and a feature from its timeline. Recheck the target on a missing feature. "
        "Leave files and history untouched during review.\n"
        "3. Answer briefly per filename. Use bbox_size_mm_xyz for the body's outer dimensions along "
        "the world axes. A component parameter may be smaller. Omit guesses. "
        "Give the current shape, any reported differences and "
        "the next step before editing. Report a fallback as a warning. Keep internal IDs private unless asked.\n"
        "If the warning says a saved body was kept, that is what you see. Earlier edits leave the visible saved body unchanged. "
        "For example, changing the original length updates the rebuild in the background. "
        "Seeing it requires a separate action such as Use Rebuilt Body (timeline.use_rebuilt). "
        "Suggest comparing both shapes on a disposable copy. Switching can remove the saved base "
        "and leave other warnings in place. Never switch during a review.\n"
        "4. For a fillet whose saved name points elsewhere, resizing can move the round even if "
        "face counts and volume stay the same. Repeating the old pick can keep the stale name. "
        "Suggest a fresh pick at a different point on the intended edge in a working copy. "
        "If the original pick was the midpoint, choose another point. "
        "Check its location after a trial resize and reopen. Only promise what you verified.\n"
        "If asked to repair it, use timeline.inspect and model.edges at the preceding feature "
        "to locate the intended edge. For a confirmed straight edge, a point halfway between "
        "the midpoint and one endpoint is on that edge. Never interpolate a curved edge this way. "
        "Confirm the warning cleared, inspect the updated pick and check the actual rounded faces. "
        "Stop on an ambiguous pick. A review alone never authorizes a repair."
    ),
}


NATIVE_HINTS = {
    "cadcraft": """PDF conversion procedure for CADCraft

Apply these instructions only when importing a PDF. The worked example above is unrelated. Use the user's file name directly. No file search, command_line or placeholder geometry.
1. For a new metric drawing, call inspect_drawing({}) then new_drawing({"metric":true}) even if the app looks blank. Check execute({"command":"getvar","params":{"name":"INSUNITS"}}) returns 4 for millimetres. For an inch drawing use metric false and units 1. If adding to an existing drawing, preserve its units and contents.
2. Import once via execute({"command":"pdfimport","params":{"path":"Plan.pdf","page":1,"scale":1,"text":true,"fills":true,"lineweights":true}}). Use the requested path and 1-based page. Paper size or no user-supplied scale means scale 1, uncalibrated. Never reimport or resize to match printed labels. For a user-specified plot ratio 1:N, restore actual size with scale N unless the user wants paper size. A 1:2 plot needs "scale":2 (double paper size). A 1:5 plot needs "scale":5. Keep a 1:1 sheet at scale 1. Check the scale value before saving. Report warnings and substituted fonts. For an image-only scan, stop without saving. Explain tracing and text recognition.
3. Use query_entities({"type":"Polyline","brief":true}) to inspect vertices. For a rectangular outline use execute({"command":"dist","params":{"p1":[x1,y1],"p2":[x2,y2]}}) with two actual opposite corners. The measured width and height are absolute dx and dy. Never report the diagonal as a side. Report printed dimensions separately. Before reporting a diameter, execute({"command":"measuregeom","params":{"mode":"radius","handle":"actual handle","point":[x,y]}}) on the circle or polyline arc. Use a vertex of the arc. Report diameter directly from the tool. Printed labels are separate. Do not double the measured value. When requested, change a label with find_text({"contains":"old label"}) then execute({"command":"textedit","params":{"handle":"ID","text":"new label"}}).
4. Save the new drawing once. Reopen it with open, check counts, geometry and editable text. Preserve the PDF. Unless the user gave a scale, finish by reporting measured paper dimensions as uncalibrated, even if a printed label differs. No rescaling, extra files or renders.""",
    "wordcraft": "For this compact menu, prefer create_document when creating a document. Use the available tools for folder and document checks.",
    "deckcraft": "This compact menu uses create_presentation for a new deck. Activate a slide with go_to_slide before editing its content.",
    "solidcraft": """Use the SolidCraft tools listed for this session. For a named input file, start directly with the open or import tool. The empty-project example only applies to new designs. Open an existing .sc with open({"path":"Review.sc"}), substituting the actual path. If asked to make an edited copy, work in that design and save it to the new path once. For an existing .dxf call import_dxf({"path":"Plan.dxf"}) directly. It creates the design and separates geometry and editable text. Report import warnings. For a single input you can omit document to stay on the design you opened. With multiple inputs pass the matching document_id as document on every inspection or edit. A sketch ID or a tab number cannot identify the design.
Use one offset per inspection. Never send both, even when both are zero. Inspect the linework with execute({"command":"sketch.inspect","params":{"sketch":"Drawing"},"curve_offset":0}). Use curve pages only for the linework you need. For labels use execute({"command":"sketch.inspect","params":{"sketch":"Text"},"label_offset":0}). Substitute the actual sketch names. Read additional label pages only when next_offset is a number. Never count letters by their outlines. To change text run sketch.edit on its sketch, sketch.edit_text with {"link":"actual ID","text":"requested words"}, then sketch.finish.
For a flat profile, use the Drawing sketch's largest_profile.area_mm2, already net of holes. Check opening_count. To change guides, check page_lines_off_outline against the requested dividers, centerlines and dimension marks. Verify every ID and the count. First enter the sketch with execute({"command":"sketch.edit","params":{"sketch":"Drawing"}}). Then use sketch.construction with {"curves":["actual IDs"],"value":true}, then sketch.finish. Keep the outline and circular arcs. Verify construction_count and profile_count.
To extrude one plate with round holes from a prepared sketch, use execute({"command":"solid.extrude","params":{"sketch":"Drawing","distance":6,"operation":"new","body_name":"Plate"}}). Substitute the actual sketch, thickness and body name. Keep the existing sketches. Omit profiles when the drawing has one outline and nested holes. Setting profiles to "all" fills the holes. For a more complex design select the material by a point away from the holes. For body dimensions and volume call measure({}) and use its bbox and volume_mm3. Omit items. Use inspect.section.measure only for a requested cut through solid bodies. A flat sketch has no such cut.
Save the requested result once. Reopen that exact file. Verify a flat drawing by reading the saved Drawing curve page and Text label page. For a solid, measure({}) again. Before saving and after reopening a perforated plate, verify net area times thickness against volume. Read plate_check. If the checks disagree, do not claim success. Never infer open holes from the bounding box. For a dimension check, open and measure without editing. Answer the question first. A verified plate_check means the measured part agrees with the rectangular outline and circular openings. Report a discrepancy only when a specific check shows one. Finish without more saves.
For measurement or inspection only, keep the design and history unchanged. Use read-only calls after opening. For a section at a world coordinate use execute({"command":"inspect.section.measure","params":{"plane":"XY","at":12}}). Substitute the requested plane and coordinate. Review unmeasured on every cut. If any bodies are omitted, name them and label area_mm2 a subtotal. Give a separate estimate only if independent_check supplies estimated_sum_mm2. State the method. Otherwise say the total could not be verified. Do not use bounding boxes, edit geometry, change views, undo, redo or save to measure.

When working on separate parts, keep each new_design result's document_id. Finish the requested geometry in the first design before starting the next one. The title, file path and document ID are separate. Never select a design by name if two have the same title.

These are calls to mcp__solidcraft. Use only registered tool functions. Use execute for document commands.
• execute({"command":"document.list","params":{}}) returns documents and active_document_id. Use it to find open drafts, including unsaved changes.
• execute({"command":"document.activate","params":{"document_id":"ID"}}) switches to an already open design. Replace ID with the actual ID returned by new_design or document.list. Keep the other designs open. To return to an unsaved design use its ID. Opening a file is a different operation.
• measure({"document":"ID","summary":true}) verifies the right design without moving focus. Keep track of its dimensions and volume.
• save({"document":"ID"}) uses the default filename for that design. If the user asked for a specific filename, add "path":"Tile.sc". A different path is Save As, leaving the old file untouched. Save in the requested order. Check the returned path every time, then execute document.list once to match each ID to its file. Only this MCP session owns its background designs. After that session ends use the saved files.

Worked example for a request to build A first, then B. Substitute the actual titles and geometry. Draft operations are sequential. Wait for each result before choosing the next tool. Do not send two new_design calls together.
1. new_design({"name":"Sample"}) → record its document_id as A.
2. create_part({"length":24,"width":10,"thickness":3}) → check the first geometry is present and the volume is 720 mm³. Keep it unsaved if requested.
3. Only now use new_design({"name":"Sample"}) → record the new ID as B.
4. create_part({"diameter":16,"thickness":2}) → check the second geometry is present.
5. execute({"command":"document.activate","params":{"document_id":"A"}}) using the actual first ID, then measure and save A by its ID. Measure and save B by its own ID. Check both receipts before reporting success. Never assume the active design is the one mentioned first.

For a saved render, check render.settings.get with the requested name. Pass that exact setup to both render.preflight and render.start. Use render.status and render.export on the same job. A screenshot is a new image and can overwrite the actual render.""",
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
    for name in WORKSHOP_GUIDES:
        path = SITE / "guides" / (name + ".txt")
        if path.is_file():
            with path.open("rb") as stream:
                result[name] = workshop_profile(name, stream.read(MAX_GUIDE_BYTES + 1))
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


DRAWING_GUIDE = """Use the CADCraft and SolidCraft tools for the requested steps only. Always preserve input files. Create only the requested outputs. Do not render previews or export extra files unless requested. If converting a PDF into an editable drawing, follow the workflow below. If the user only needs a DXF or DWG, finish in CADCraft.

Start in CADCraft. Import the PDF directly into a new drawing at the right scale. Never redraw its contents, type labels from memory or use open on a PDF in this workflow. Use the actual document, page, units and requested names. CADCraft handles the PDF. SolidCraft reads the resulting DXF. Test availability by calling pdfimport itself, even if asked to check that the file exists. No folder search is needed. Never use command_line to check files. It accepts CAD commands and cannot list files or run shell commands.

1. In mcp__cadcraft call inspect_drawing({}), then new_drawing({"metric":true}) for millimetres. Use execute({"command":"getvar","params":{"name":"INSUNITS"}}) to check for 4. For inches use metric false and check for 1. Preserve units if the user specifically asks to insert into an existing drawing.
2. Call mcp__cadcraft.execute with command "pdfimport". Include these fields in params.
- path must be the user's exact PDF filename, copied from the request with every space and letter unchanged.
- page is the requested 1-based page. Default to 1.
- scale is the number N for a 1:N plot. For example, 1:2 requires scale 2 and 1:5 requires scale 5. When the request omits scale or specifies paper size, use 1 and report uncalibrated paper dimensions. Do not infer scale from labels.
- Set text, fills and lineweights to true.
Check path and scale against the request before sending. On a file error, compare the attempted path with the user's request. Retry pdfimport only if you mistyped the path. If the exact path fails, stop without saving. Quote the error and do not substitute another file. Never fall back to opening the PDF or redrawing it. Record every item in the pdfimport warnings for the final answer, including approximate text and substituted fonts. If there is no editable vector content, stop without saving and explain tracing and OCR.
3. Call query_entities({"type":"Polyline","brief":true}). On a rectangle use execute({"command":"dist","params":{"p1":[x1,y1],"p2":[x2,y2]}}) with actual opposite corners. Width and height are absolute dx and dy. Check these against the requested model dimensions before saving. If either is wrong, stop and report the discrepancy without saving. Avoid the diagonal and page size. Before reporting a diameter, execute({"command":"measuregeom","params":{"mode":"radius","handle":"actual handle","point":[x,y]}}) on the circle or polyline arc. Use a vertex of the arc. Report diameter directly from the tool. Printed labels are separate. Do not double the measured value. For a label change use find_text({"contains":"old words"}) and execute({"command":"textedit","params":{"handle":"actual handle","text":"new words"}}). Preserve all other labels, linework, layers and fills.
4. Save the new DXF once with mcp__cadcraft.save. Use mcp__cadcraft.open on that DXF and inspect it. Verify the actual geometry, entity counts, units and text. If scale or content is wrong, stop and explain the problem. Leave the DXF unchanged after this point.
5. If a SolidCraft drawing is requested, call mcp__solidcraft.import_dxf with path set to the exact DXF just saved. Do not call open on the DXF in SolidCraft. It makes a new design with separate geometry and text sketches. Inspect the returned curve and text counts. Record the import_dxf warnings separately, including omitted hatches. Use the SolidCraft tools from now on. For an existing .sc file, begin with mcp__solidcraft.open.
6. Use mcp__solidcraft.execute({"command":"sketch.inspect","params":{"sketch":"Drawing"},"curve_offset":0}) for geometry and execute({"command":"sketch.inspect","params":{"sketch":"Text"},"label_offset":0}) for labels. Use one offset at a time. Read more pages when next_offset is numeric. If asked to change wording, use sketch.edit on the Text sketch, sketch.edit_text with {"link":"actual link ID","text":"new words"}, then sketch.finish. A DXF handle cannot identify a sketch label. Keep existing leader lines and centerlines. Before guide cleanup, profile counts can include subdivisions where these lines cross circles.
7. Keep the design flat unless asked to extrude. Use mcp__solidcraft.save once to a new SC file. Reopen that exact path once. A disk_check with status opened is a separate read-only reopen. Keep the tab open and do not call document.close. Check the disk_check result and inspect BOTH the Drawing curve page and the Text label page again. Do not claim the drawing is verified if geometry or text disagrees. Report file names, verified dimensions in model units, revisions and label counts. End with a separate line for each import. Give the original PDF import warnings, including any font substitutions or approximations. Then give the DXF import warnings, including any omitted hatch fill. A successful reopen cannot clear an earlier warning."""


def checked_pdf_guides():
    """Read only the reviewed text shipped in the checked desktop package."""
    path = SITE / "workshops.json"
    try:
        with path.open("rb") as f:
            data = f.read(131073)
    except OSError:
        return None
    if hashlib.sha256(data).hexdigest() != CHECKED_PDF_WORKSHOPS:
        return None
    return json.loads(data)


def workflow_options(servers, argv):
    """Choose a single guide for the explicitly selected desktop tools."""
    if len(servers) == 1:
        return launch_options(servers[0], argv)
    if len(servers) != 2 or set(servers) != {"cadcraft", "solidcraft"}:
        return []
    if os.environ.get("QCODEX_GUIDE"):
        return []
    # Reuse the single-app checks for command-line and account overrides.
    # Disabling either guide disables the shared workflow as well.
    if not all(launch_options(server, argv) for server in servers):
        return []
    checked = checked_pdf_guides()
    guide = checked["paired"] if checked else DRAWING_GUIDE
    return [
        "-c",
        "developer_instructions=" + json.dumps(guide, ensure_ascii=False),
    ]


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
    text = desktop_text(record)
    return ["-c", "developer_instructions=" + json.dumps(text, ensure_ascii=False)]


def desktop_text(record, *, notes=None):
    """Render the exact single-app text for a verified record, independent of preferences."""
    server = record["app"].lower()
    text = record["guide"]
    if server in STARTER_TOOLS and record["id"] == server + ".starter":
        before, marker, rest = text.partition("Tools used in the linked example\n")
        if marker:
            _, newline, after = rest.partition("\n")
            text = before + "Tools for this desktop example\n" + STARTER_TOOLS[server] + newline + after
    if server == "solidcraft" and record["id"] not in WORKSHOP_GUIDES:
        # Keep the example release in the catalog and out of the model's prompt.
        # A release number here can be mistaken for the running editor's version.
        release = record["release"]
        intro = f"You are working in SolidCraft {release} on the desktop through QCodex."
        if text.startswith(intro + "\n"):
            text = "You are working in SolidCraft on the desktop through QCodex." + text[len(intro):]
    if server in NATIVE_HINTS and record["id"] not in WORKSHOP_GUIDES:
        if notes is None:
            checked = checked_pdf_guides() if server == "cadcraft" else None
            notes = checked["notes"] if checked else NATIVE_HINTS
        text += "\n" + notes[server]
    if server in STARTER_TIPS and record["id"] == server + ".starter":
        text += "\n" + STARTER_TIPS[server]
    return text


def desktop_guides(profiles, practice):
    """Render a catalog without reading the builder's own desktop preferences."""
    return {
        item["id"]: desktop_text(item, notes=practice["notes"])
        for item in [*profiles, *practice["profiles"]]
    }


def catalog_script(records, practice):
    """Keep the measured guide bytes intact and ship the launcher text beside them."""
    rendered = desktop_guides(json.loads(records)["profiles"], practice)
    data = {**practice, "desktopGuides": rendered}
    return (
        "const RECORDS=" + json.dumps(records, ensure_ascii=False)
        + ";\nconst DATA=JSON.parse(RECORDS);\nconst PRACTICE="
        + json.dumps(data, ensure_ascii=False) + ";\n"
    ).encode()
