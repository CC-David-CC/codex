"""Regenerate the SVGs in this directory from their CSVs with Python 3."""

import csv
from html import escape
from pathlib import Path

ROOT = Path(__file__).resolve().parent
ink = "#132B44"
soft = "#49627B"
teal = "#007966"
mint = "#DAF3EC"
amber = "#974516"
peach = "#FFE6D2"
line = "#DAE5ED"
blue = "#3F679F"
white = "#FFFFFF"


def read(file):
    with (ROOT / (file + ".csv")).open() as f:
        return list(csv.DictReader(f))


def box(x, y, w, h, fill, r=0):
    parts.append(
        f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{r}" fill="{fill}"/>'
    )


def label(x, y, value, size=18, color=ink, bold=False, anchor="start"):
    parts.append(
        f'<text x="{x}" y="{y}" font-size="{size}" font-weight="{700 if bold else 400}" fill="{color}" text-anchor="{anchor}">{escape(str(value))}</text>'
    )


def start(num, title, subtitle, h):
    parts.clear()
    parts.append(
        f'<svg xmlns="http://www.w3.org/2000/svg" width="1120" height="{h}" viewBox="0 0 1120 {h}" font-family="DejaVu Sans, sans-serif" role="img"><title>{escape(title)}</title><desc>{escape(subtitle)}</desc>'
    )
    box(0, 0, 1120, h, white)
    box(0, 0, 1120, 7, teal)
    label(38, 44, "QCODEX    /    CRAFT    +    " + num, 15, teal, True)
    label(38, 92, title, 34, ink, True)
    label(38, 128, subtitle, 18, soft)


def save(file):
    (ROOT / (file + ".svg")).write_text("\n".join(parts + ["</svg>", ""]))


def badge(x, y, passed, w=88):
    box(x, y, w, 33, mint if passed else peach, 6)
    label(
        x + w / 2,
        y + 23,
        "PASS" if passed else "MISS",
        16,
        teal if passed else amber,
        True,
        "middle",
    )


def bar(x, y, value, maximum, width, color):
    box(x, y, width, 12, "#EDF2F6", 5)
    box(x, y, round(width * value / maximum, 2), 12, color, 5)


parts = []


def workflows():
    data = read("workflows")
    start(
        "01",
        "Saved files across 22 workflows",
        "Reasoning off. The baseline had six examples. Latest results include retries and guide changes.",
        565,
    )
    for x, t in [
        (40, "APP"),
        (205, "PASSED BEFORE"),
        (433, "PASSED AFTER"),
        (690, "TOOL CALLS"),
        (920, "CALL ERRORS"),
    ]:
        label(x, 177, t, 15, soft, True)
    for i, app in enumerate(["Word", "Deck", "Grid", "PDF", "Solid", "Total"]):
        group = [
            r for r in data if app == "Total" or r["task"].startswith(app.lower() + "_")
        ]
        y = 194 + 51 * i
        if app == "Total":
            box(25, y, 1070, 48, "#EFF5FA", 6)
        label(40, y + 31, app, 19, ink, True)
        for k, x, color in [("before", 205, blue), ("after", 433, teal)]:
            count = sum(r["result_" + k] == "PASS" for r in group)
            bar(x, y + 18, count, len(group), 114, color)
            label(x + 127, y + 31, f"{count}/{len(group)}", 18, color, True)
        for measure, x in [("calls", 690), ("errors", 920)]:
            pair = [
                sum(int(r[measure + "_" + k]) for r in group)
                for k in ("before", "after")
            ]
            label(x, y + 31, f"{pair[0]} to {pair[1]}", 18, ink, app == "Total")
    label(
        40,
        535,
        "One selected result per task and stage. Tasks without a retry retain their baseline result.",
        16,
        soft,
    )
    save("workflows")


def reasoning():
    data = read("reasoning")
    start(
        "02",
        "Same Deck task, four reasoning levels",
        "One run per setting. Success requires the two missing entries on slide 2 and unchanged slides 1 and 3.",
        695,
    )
    maximum = max(1, max(float(r["seconds"]) for r in data))
    for idx, menu in enumerate(["Original", "Corrected"]):
        x = 38 + idx * 540
        label(x, 188, menu + " menu", 24, ink, True)
        box(x, 205, 505, 2, line)
        for dx, t in [(0, "EFFORT"), (93, "FILE"), (196, "CALLS"), (280, "TURN TIME")]:
            label(x + dx, 236, t, 15, soft, True)
        for j, k in enumerate(["off", "low", "high", "xhigh"]):
            row = next(
                (r for r in data if r["menu"] == menu and r["effort"] == k), None
            )
            if not row:
                continue
            y = 255 + j * 67
            label(x, y + 24, k, 20, ink, True)
            badge(x + 93, y, row["result"] == "pass", 78)
            label(x + 215, y + 24, row["calls"], 20, ink, True, "middle")
            value = float(row["seconds"])
            bar(x + 280, y + 11, value, maximum, 148, teal if idx else blue)
            label(x + 501, y + 24, f"{value:.1f}s", 17, ink, True, "end")
            box(x, y + 49, 504, 1, line)
    label(38, 559, "Which slide did the first text edit target?", 22, ink, True)
    for idx, menu in enumerate(["Original", "Corrected"]):
        x = 38 + idx * 540
        label(x, 600, menu, 17, soft, True)
        for j, k in enumerate(["off", "low", "high", "xhigh"]):
            row = next(
                (r for r in data if r["menu"] == menu and r["effort"] == k), None
            )
            if not row:
                continue
            edits = row["text_edit_slide_indices"].split()
            label(x + 105 + j * 102, 600, k, 15, soft)
            label(
                x + 105 + j * 102,
                626,
                "Slide " + str(int(edits[0]) + 1) if edits else "Other",
                16,
                teal if edits and edits[0] == "1" else amber,
                True,
            )
    label(
        38,
        669,
        "Slide 2 is the target. A corrected mistake still earns a pass. Times include model generation and tools.",
        16,
        soft,
    )
    save("reasoning")


def continuity():
    data = read("continuity")
    start(
        "03",
        "Five turns in the same document",
        "Saved-file checks and MCP calls per user turn. The five main rows use the latest trial for each app.",
        813,
    )
    for j, t in enumerate(["Take over", "Revise", "Scenario", "Recover", "Finish"]):
        label(309 + 172 * j, 182, t, 18, ink, True, "middle")
    for i, app in enumerate(
        [
            "Word",
            "Deck",
            "Grid",
            "PDF",
            "Solid",
            "Deck original",
            "Deck activation",
            "PDF initial",
        ]
    ):
        y = 202 + 61 * i + (62 if i >= 5 else 0)
        if i == 5:
            label(38, y - 23, "EARLIER TRIALS", 16, soft, True)
        label(38, y + 33, app, 19, ink, True)
        for j in range(5):
            row = next(
                (r for r in data if r["app"] == app and int(r["turn"]) == j + 1), None
            )
            if not row:
                continue
            passed = row["result"] == "pass"
            box(229 + 172 * j, y, 160, 49, mint if passed else peach, 7)
            label(
                309 + 172 * j,
                y + 21,
                "PASS" if passed else "MISS",
                16,
                teal if passed else amber,
                True,
                "middle",
            )
            total = int(row["calls"])
            label(
                309 + 172 * j,
                y + 40,
                f"{total} call" if total == 1 else f"{total} calls",
                14,
                ink,
                False,
                "middle",
            )
    label(
        38,
        783,
        "Reasoning off. The scenario is a deliberate temporary change. Recovery is requested in the following turn.",
        16,
        soft,
    )
    save("continuity")


def turns():
    data = read("reasoning")
    start(
        "04",
        "Inside a single user turn",
        "One square per action, in order. A round can include several actions. All eight runs used one user request.",
        850,
    )
    colors = {
        "tool": "#BCCCDC",
        "activate": blue,
        "target": teal,
        "other": "#CF5B23",
        "save": ink,
        "shell": "#9460AB",
    }
    for x, (k, text) in zip(
        [38, 220, 383, 555, 775, 902],
        zip(
            colors,
            [
                "Other MCP",
                "Activate",
                "Edit target",
                "Edit other slide",
                "Save",
                "Shell",
            ],
        ),
    ):
        box(x, 166, 18, 18, colors[k], 3)
        label(x + 26, 181, text, 16)
    for j, menu in enumerate(["Original", "Corrected"]):
        y = 231 + 271 * j
        label(38, y, menu + " menu", 21, ink, True)
        for x, t in [(760, "ROUNDS"), (878, "ACTIONS"), (1010, "FILE")]:
            label(x, y, t, 15, soft, True)
        for i, row in enumerate(r for r in data if r["menu"] == menu):
            yy = y + 20 + i * 53
            label(38, yy + 24, row["effort"], 19, ink, True)
            steps = row["steps"].split()
            for k, step in enumerate(steps):
                box(136 + 32 * k, yy + 4, 26, 26, colors[step], 4)
            label(799, yy + 24, row["tool_rounds"], 19, ink, True, "middle")
            label(919, yy + 24, len(steps), 19, ink, True, "middle")
            badge(989, yy, row["result"] == "pass")
    label(
        38,
        792,
        "Rounds are estimated from groups of tool starts between app-server token usage updates.",
        16,
        soft,
    )
    label(
        38,
        818,
        "Actions include shell calls. Low on the original menu ran two directory checks outside DeckCraft.",
        16,
        soft,
    )
    save("turns")


def cross_app():
    data = read("cross_app")
    start(
        "05",
        "One estimate through four apps",
        "The task uses a PDF quote to produce a spreadsheet, a sponsor memo and a two-slide decision brief.",
        584,
    )
    for x, t in [
        (38, "USER TURN"),
        (332, "MCP CALLS"),
        (837, "SECONDS"),
        (987, "HINTS"),
    ]:
        label(x, 179, t, 15, soft, True)
    max_calls = max(int(r["mcp_calls"]) for r in data)
    for j, task in enumerate(["PDF to Grid", "Word memo", "Deck presentation"]):
        y = 202 + 97 * j
        label(
            38,
            y + 40,
            f"{j + 1}   {task.replace('Deck presentation', 'Deck brief')}",
            19,
            ink,
            True,
        )
        for i, trial in enumerate(["First", "Revised"]):
            r = next(
                (v for v in data if v["task"] == task and v["trial"] == trial), None
            )
            if not r:
                continue
            color = blue if not i else teal
            yy = y + i * 33
            label(248, yy + 22, trial, 15, color, True)
            bar(332, yy + 9, int(r["mcp_calls"]), max_calls, 405, color)
            label(781, yy + 22, r["mcp_calls"], 18, ink, True, "end")
            label(904, yy + 22, f"{float(r['seconds']):.1f}", 18, ink, True, "end")
            label(1012, yy + 22, r["hints"], 18, ink, True, "middle")
        box(38, y + 72, 1040, 1, line)
    label(
        38,
        515,
        "First run received one row-label hint during the spreadsheet turn. The second used revised examples.",
        16,
        soft,
    )
    label(
        38,
        544,
        "Each run used a fresh thread with reasoning off. Shorter bars mean fewer calls. Check files separately.",
        16,
        soft,
    )
    save("cross_app")


def handoffs():
    data = read("handoffs")
    start(
        "06",
        "Unsaved edits in open desktop windows",
        "A second MCP client simulated a teammate. Each trial used two model turns with an edit between them.",
        607,
    )
    for i, t in enumerate(
        ["APP", "TRIAL 1", "TRIAL 2", "TRIAL 3", "TRIAL 4", "FINAL SAVE CHECK"]
    ):
        label([40, 158, 278, 398, 518, 652][i], 185, t, 15, soft, True)
    for j, app in enumerate(["Word", "Deck", "Grid", "PDF", "Solid"]):
        y = 208 + j * 61
        group = [r for r in data if r["app"] == app]
        label(40, y + 23, app, 19, ink, True)
        for i, row in enumerate(group):
            badge(151 + 120 * i, y, row["result"] == "pass")
        label(
            652,
            y + 22,
            [
                "Avery retained in plan and action",
                "Noel assigned on rollout slide",
                "Quantity 9 and revised total 91",
                "Inez assigned to check dates",
                "14 mm with four holes preserved",
            ][j],
            18,
        )
        box(40, y + 46, 1040, 1, line)
    label(
        40,
        549,
        "Each retry started fresh. The trials include setup and menu changes, so they are not independent repeats.",
        16,
        soft,
    )
    label(
        40,
        576,
        "Edits were sequential. No simultaneous typing, conflict resolution or real-person collaboration was tested.",
        16,
        soft,
    )
    save("handoffs")


def silo_calls():
    data = read("silo_calls")
    height = 265 + 56 * len(data)
    start(
        "07",
        "Tool calls for multi-turn app trials",
        "Single reasoning-off runs. Each row represents three requests and independently inspected saved content.",
        height,
    )
    label(40, 176, "APP AND WORKFLOW", 15, soft, True)
    label(965, 176, "CALLS", 15, soft, True, "end")
    label(1065, 176, "ERRORS", 15, soft, True, "end")
    for n, row in enumerate(data):
        y = 205 + 56 * n
        label(40, y + 21, row["app"] + " · " + row["workflow"], 17, ink, True)
        box(390, y, int(row["mcp_calls"]) * 22, 24, teal if n % 2 == 0 else blue, 4)
        label(965, y + 21, row["mcp_calls"], 18, ink, True, "end")
        label(1065, y + 21, row["tool_errors"], 18, ink, True, "end")
    label(
        40,
        height - 55,
        "Errors include deliberate missing-file tests. NoteCraft also attempted to open a window in headless mode.",
        15,
        soft,
    )
    label(
        40,
        height - 27,
        "Compare only within context. Tool calls do not measure quality or prove simultaneous editing.",
        15,
        soft,
    )
    save("silo_calls")


if __name__ == "__main__":
    silo_calls()
    workflows()
    reasoning()
    continuity()
    turns()
    cross_app()
    handoffs()
