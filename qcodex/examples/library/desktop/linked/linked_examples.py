"""Optional final checks for installed desktop examples. No tool calls are issued here."""

import hashlib
import json
from typing import NamedTuple


class Example(NamedTuple):
    recipe_sha256: str
    requires: tuple[str, ...]
    note: str


# Each note belongs to one tested exercise. Never apply sample-specific actions or
# numbers to a different recipe that happens to use the same tool.
EXAMPLES = {
    "cad": Example(
        "c6f3cd5b0f5162a2635e51b2ebcfdb2f1e0e14552ba60e4dfef1dd4c149971d9",
        ("execute", "ui_inspect"),
        "For the linked Plan.dxf example, check the active drawing with ui_inspect{}. "
        'Fit the plate using execute{"command":"zoom.extents","params":{}} then '
        'execute{"command":"zoom.out","params":{}}. Check the full outline and '
        "hole are in view. Leave unrelated tabs alone.",
    ),
    "deck": Example(
        "d74526411c98258361baee5ca32ca8b5bc4703bcc372439c4a6c0f1fc15be6c3",
        ("go_to_slide", "inspect_slide", "render_slide"),
        'In the linked Gardens example, go_to_slide{"index":1} targets slide 2 for '
        'the agent. Confirm with inspect_slide{} and show render_slide{"slide":1}. '
        "The person can still be viewing the cover. Leave their selection alone.",
    ),
    "effect": Example(
        "bb59eefe34bb9da93608c24e0239584b0275f1c04467dde16298fcb1df2309a4",
        ("ui_inspect", "ui_set", "execute_command"),
        "The linked Welcome title starts offscreen. Check ui_inspect{} for the "
        "reopened composition, stopped with no dialog. If ui.start_screen is true, "
        'use ui_set{"home":false}. Show the centered title with '
        'execute_command{"command":"time.set","params":{"time":1.5}}. '
        "Verify the same activeComp, Home closed and time 1.5 with ui_inspect{}.",
    ),
    "fig": Example(
        "9e7a11af0b73bc94b180cd636316ceca8e0e35bea7d1cf2f4f64716281e74c9b",
        ("inspect_ui", "run_command"),
        "For the linked card example, confirm the reopened file with inspect_ui{}. "
        'Use run_command{"command":"view.zoomFit","params":{}} to show the whole '
        "frame. Check the same file is still clean with inspect_ui{}.",
    ),
    "light": Example(
        "61a5387a11896a61fa252cf9b162ccdb28df23541475a09fd73dfa20188a8bcf",
        ("render_preview", "list_widgets"),
        'Show render_preview{"id":26,"max_side":120}, replacing example ID 26 '
        "with the numeric photo ID of the reimported Proof.png. "
        'Check list_widgets{"filter":"welcome"}. If the tour is in front, '
        "tell the person they can choose Next or Skip. Leave that choice to them.",
    ),
    "material": Example(
        "69f7036777c92eb136d0041cba16eb484fda3406ec37616143bd3236f00d4d37",
        ("ui_inspect", "ui_input"),
        "For the linked Tide example, check ui_inspect{}. Only if the saved "
        "package is active, state.windows.home is true and there is no dialog, "
        'drag or unsaved work, send ui_input{"events":[{"type":"key","key":"Escape"}]} '
        "once. Verify Home closed with ui_inspect{}. Keep Show at startup unchanged.",
    ),
    "pdf": Example(
        "008d9338dea827dd9891a3884012aa946c2e4121240e131bac07d2336631f726",
        ("text_extract", "ui_open", "ui_state"),
        'Check Report Notes using text_extract{"doc":"$doc"} with the ID from '
        "opening the copy. Check ui_state{} separately. If the copy is absent "
        'and no open or prompt is pending, use ui_open{"path":"copy.pdf"} once. '
        "Recheck ui_state{} for the active output path and one page. A pending "
        "open is incomplete. Window IDs can differ from tool document IDs.",
    ),
}


def digest(recipe):
    data = json.dumps(recipe, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(data.encode("utf-8")).hexdigest()


def linked_note(app, recipe, available):
    """Append only when all the steps and final checks are actually available."""
    example = EXAMPLES.get(app)
    if example is None or digest(recipe) != example.recipe_sha256:
        return ""
    if not all(name in available for name in example.requires):
        return ""
    if not all(name in available for name, _ in recipe["steps"]):
        return ""
    return " " + example.note
