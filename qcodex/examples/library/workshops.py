"""Build desktop practice sets from reviewed local ZIPs and the launcher's own text."""

import io
from dataclasses import dataclass
from hashlib import sha256
from pathlib import Path, PurePosixPath
from zipfile import ZipFile

from desktop.public_guides import (
    DRAWING_GUIDE,
    NATIVE_HINTS,
    WORKSHOP_GUIDES,
    workshop_profile,
)

DESKTOP = Path(__file__).resolve().parent / "desktop"
CAD = "CADCraft"
SOLID = "SolidCraft"
PAIR = (CAD, SOLID)
COMMAND = {
    CAD: "qcodex --app cad",
    SOLID: "qcodex --app solid",
    PAIR: "qcodex --apps cad,solid",
}


@dataclass(frozen=True)
class Task:
    name: str
    request: str
    source: str
    check: str
    editor: str | tuple = ""
    extra: str = ""


@dataclass(frozen=True)
class Workshop:
    title: str
    archive: str
    apps: tuple
    summary: str
    notes: str
    tasks: tuple
    preview: bool | str = True
    guide: str = ""


WORKSHOPS = {
    "pdf-to-cad": Workshop(
        "Make a PDF drawing editable",
        "cadcraft/PDF-to-CAD.zip",
        (CAD,),
        "Check the scale, change a label and save a DXF. Compare a vector page with a scan.",
        "Open CADCraft - PDF to DXF/index.html after extracting this ZIP. A PDF plot can recover editable entities. Rebuild constraints and check critical dimensions yourself.",
        (
            Task(
                "Vector page",
                "Try this.txt",
                "Shelf.pdf",
                "Look for 26 objects, eight editable labels, REV B and a 120 × 60 mm outline with two 12 mm holes. CADCraft substitutes a font.",
            ),
            Task(
                "Scanned page",
                "Try the scan.txt",
                "Shelf.pdf",
                "Page 2 has no editable vectors. Expect an explanation and no new drawing. The archive includes a separate trace for comparison.",
            ),
        ),
    ),
    "pdf-sketch": Workshop(
        "From PDF to sketch",
        "solidcraft/from-pdf/From-PDF.zip",
        PAIR,
        "Use both editors to make a DXF and a flat sketch. Check both holes before an optional extrusion.",
        "Open SolidCraft - PDF to sketch/index.html after extraction. The combined request needs CADCraft and SolidCraft. The later steps use SolidCraft alone.",
        (
            Task(
                "Both apps",
                "Both apps.txt",
                "Shelf.pdf",
                "Plan.dxf should say REV B. Review.sc should say REV C with 26 curves and eight editable labels in separate sketches. Verify two 12 mm holes, the skipped hatch and the font notice.",
                PAIR,
            ),
            Task(
                "Start with DXF",
                "Try this.txt",
                "Plan.dxf",
                "Reopen Review.sc. Check the Drawing and Text sketches, eight labels, REV C and a 120 × 60 mm outline.",
                SOLID,
            ),
            Task(
                "Clean the profile",
                "Prepare the sketch.txt",
                "Reference/Review.sc",
                "Prepared.sc should have 14 construction lines, two openings and 6,973.805 mm² of material.",
                SOLID,
            ),
            Task(
                "Make a plate",
                "Optional plate.txt",
                "Reference/Prepared.sc",
                "Plate.sc should have a 6 mm extrusion and two open holes. Check the volume is 41,842.832 mm³.",
                SOLID,
            ),
        ),
    ),
    "more-pdfs": Workshop(
        "Four kinds of PDF",
        "cadcraft/More-PDFs.zip",
        (CAD,),
        "Try a second page, a rotated view, a text sheet and a plot with outlined letters.",
        "Use one source at a time. Compare your file against the Reference folder. A visible letter may be a collection of curves.",
        (
            Task(
                "Second page",
                "Requests/Both.txt",
                "Both.pdf",
                "Reopen Bookcase.dxf. Check 15 objects, seven text items, REV C and the note “2 holes Ø 12”.",
            ),
            Task(
                "Rotated view",
                "Requests/Rotate.txt",
                "Rotate.pdf",
                "In Turn.dxf the outline should measure about 59.98 × 120 mm. Preserve the rotation and REV A.",
            ),
            Task(
                "Text only",
                "Requests/Notes.txt",
                "Notes.pdf",
                "Check for five editable text items, the diameter symbol and REV C in Notes.dxf. There should be no drawn lines.",
            ),
            Task(
                "Outlined letters",
                "Requests/Plotted.txt",
                "Plotted.pdf",
                "Expect 92 lines, 42 polylines, one hatch and no editable text in Outline.dxf.",
            ),
        ),
        False,
    ),
    "shuttle-span": Workshop(
        "Assembly and drawing review",
        "solidcraft/workshop/SolidCraft-Workshop.zip",
        (SOLID,),
        "Test a four-part linkage in motion or inspect a dimensioned sheet before exporting it.",
        "Extract this ZIP and open Workshop/index.html for the interactive comparison. Use a separate working copy of each design.",
        (
            Task(
                "Shuttle",
                "Shuttle.txt",
                "Projects/Shuttle.sc",
                "Compare My turn.sc with Quarter turn.sc. Inspect the four components, three revolute joints and slider at 90°.",
                extra="Shuttle-guide.txt",
            ),
            Task(
                "Span",
                "Span.txt",
                "Projects/Span.sc",
                "Compare My review.pdf with the supplied Span.pdf. Check the sheet and dimensions and keep Span.sc unchanged.",
                extra="Span-guide.txt",
            ),
        ),
    ),
    "two-tiles": Workshop(
        "Two designs, one title",
        "solidcraft/Two-tiles.zip",
        (SOLID,),
        "Switch between independent drafts and verify what happens after Save As.",
        "Use the compact SolidCraft desktop profile. Start each exercise in a new directory and compare both saved files with the references.",
        (
            Task(
                "Same title",
                "Same title/Try this.txt",
                "",
                "Open Harbor.sc and Harbor 2.sc separately. The two designs should keep their different sizes.",
                extra="Guide.txt",
            ),
            Task(
                "Save As",
                "Save As/Try this.txt",
                "",
                "Check Tile.sc and Dock.sc independently. The original file must retain its original geometry.",
                extra="Guide.txt",
            ),
            Task(
                "Practice",
                "Independent practice/Try this.txt",
                "",
                "Open Quay.sc and Quay 2.sc and compare the two different tiles.",
                extra="Guide.txt",
            ),
        ),
        False,
    ),
    "solidcraft-meridian": Workshop(
        "Meridian · Raise a wire sculpture",
        "solidcraft/Meridian-0.78.zip",
        (SOLID,),
        "Adjust one height and check the saved measurements on a sculpture drawn with polar coordinates.",
        "Use SolidCraft 0.78 on desktop. Saving in 0.77 can remove the named measurements. Open Meridian/index.html to compare the three views.",
        (
            Task(
                "Raise the post",
                "Try-it.txt",
                "Meridian.sc",
                "Reopen Afternoon.sc. Look for eight closed bodies, a height of 76.900 mm, a post volume of 326.726 mm³ and an unchanged 52 mm base diameter.",
            ),
        ),
        preview="Views/Tall-iso.png",
        guide="solidcraft.meridian",
    ),
    "solidcraft-cove": Workshop(
        "Cove · Fold a stationery tray",
        "solidcraft/Cove-0.78.zip",
        (SOLID,),
        "Raise both sides of a sheet metal tray. Check the flat pattern and bend table against the folded model.",
        "Use SolidCraft 0.78 on desktop. Open Cove/index.html to compare the folded tray and blank. Work in a new folder so your files stay separate from the references.",
        (
            Task(
                "Raise both sides",
                "Try-it.txt",
                "Cove.sc",
                "High.sc keeps the 164 × 92 mm footprint and three holes. High.dxf is 164 × 138.283 mm. In High.csv check both 90° bends for a 3.142 mm allowance each.",
            ),
        ),
        preview="High.png",
        guide="solidcraft.cove",
    ),
    "solidcraft-atlas": Workshop(
        "Atlas · Move one of 100 drawers",
        "solidcraft/Atlas-0.78.zip",
        (SOLID,),
        "Drive one of two sliding drawers and check a 505-solid cabinet for collisions in a 25-pose motion study.",
        "Use SolidCraft 0.78 on desktop. Start each task from the original Atlas.sc. If you move a drawer by hand, choose Capture Position when saving. Open Atlas/index.html to compare the two drawers.",
        (
            Task(
                "Open Maps",
                "Try-it.txt",
                "Atlas.sc",
                "Reopen Maps-72.sc. The Maps tip is at Y = −86 mm and Prints stays at −14 mm. Maps can move 24 mm farther. Check all 25 poses for contact.",
            ),
            Task(
                "Open Prints",
                "Switch.txt",
                "Atlas.sc",
                "Reopen Prints-48.sc. The Maps tip stays at Y = −14 mm and Prints reaches −62 mm. Prints can move 48 mm farther. Check all 25 poses for contact.",
            ),
        ),
        preview="Maps-72-Drawers.png",
        guide="solidcraft.atlas",
    ),
    "solidcraft-prism": Workshop(
        "Prism · A colour dial",
        "solidcraft/Prism-0.79.zip",
        (SOLID,),
        "Turn a dial, check its fit and inspect a section. Compare two motor simulations to find out where braking energy goes.",
        "Use SolidCraft 0.79 on desktop. Extract the whole ZIP and open Prism/index.html to compare results. Use a fresh copy of Prism.sc for each request.",
        (
            Task(
                "Turn the dial",
                "Turn.txt",
                "Prism.sc",
                "The test starts at 0° before the move. With the accepting supply the motor passes without warnings. Reopen Apricot.sc and check that +45° puts Apricot at (32, 0) mm under the pointer.",
            ),
            Task(
                "Check the fit",
                "Try-it.txt",
                "Prism.sc",
                "In Ready.sc the diameter is 93.50 mm and the worst-case range improves from 0.10–0.50 to 0.30–0.70 mm. Both saved volume measurements still work.",
            ),
            Task(
                "Inspect a slice",
                "Inspect.txt",
                "Prism.sc",
                "The case diameters are 94 and 100 mm. The dial diameters are 8.50 and 93.70 mm. The case wall is 3 mm thick. Two frames share datum A and both references resolve.",
            ),
            Task(
                "Follow the energy",
                "Power.txt",
                "Prism.sc",
                "Both simulations pass with 779.326 µJ of winding heat. Only one supply accepts the 18.393 µJ returned. The other triggers a warning. Check that the original stays unchanged.",
            ),
        ),
        preview="Views/Apricot-top.png",
        guide="solidcraft.prism",
    ),
}


def _read(archive):
    files = {}
    roots = set()
    with ZipFile(io.BytesIO(archive)) as z:
        for entry in z.infolist():
            path = PurePosixPath(entry.filename)
            if (
                entry.is_dir()
                or path.is_absolute()
                or len(path.parts) < 2
                or str(path) != entry.filename
                or ".." in path.parts
                or "\\" in entry.filename
                or ":" in entry.filename
                or entry.external_attr >> 28 not in (0, 8)
            ):
                raise ValueError(f"Unexpected workshop path {path}")
            roots.add(path.parts[0])
            name = "/".join(path.parts[1:])
            if name in files:
                raise ValueError(f"Duplicate workshop file {name}")
            files[name] = z.read(entry)
    if len(roots) != 1:
        raise ValueError("A workshop needs one top-level folder")
    return files


def collect(output):
    """Return a separate inventory so dated starter records and guide IDs stay stable."""
    sets = []
    profiles = {}
    for slug, spec in WORKSHOPS.items():
        path = DESKTOP / spec.archive
        archive = path.read_bytes()
        files = _read(archive)
        name = "workshops/" + path.name
        if name in output:
            raise ValueError(name)
        output[name] = archive
        preview = ""
        if spec.preview:
            preview = f"workshops/{slug}.png"
            output[preview] = (
                files[spec.preview]
                if isinstance(spec.preview, str)
                else (path.parent / "preview.png").read_bytes()
            )
        if spec.guide:
            text = files["Guide.txt"].decode().strip().encode()
            profile = workshop_profile(spec.guide, text)
            if spec.guide in profiles or spec.apps != (profile["app"],):
                raise ValueError(f"Unexpected guide in {slug}")
            profiles[spec.guide] = dict(profile, workshop=slug)
            output[f"guides/{spec.guide}.txt"] = text
        tasks = []
        for task in spec.tasks:
            if task.source and not files[task.source]:
                raise ValueError(task.source)
            editor = task.editor or spec.apps[0]
            tasks.append(
                {
                    "title": task.name,
                    "input": task.source,
                    "command": (f"QCODEX_GUIDE={spec.guide} " if spec.guide else "")
                    + COMMAND[editor],
                    **({"guide": spec.guide} if spec.guide else {}),
                    "prompt": files[task.request].decode().strip(),
                    "check": task.check,
                    "profile": "pair" if editor == PAIR else editor,
                    "example": files[task.extra].decode() if task.extra else "",
                    "full": files["Full menu.txt"].decode().strip()
                    if editor == PAIR
                    else "",
                }
            )
        sets.append(
            {
                "id": slug,
                "title": spec.title,
                "apps": spec.apps,
                "file": name,
                "size": len(archive),
                "sha256": sha256(archive).hexdigest(),
                "preview": preview,
                "summary": spec.summary,
                "notes": spec.notes,
                "tasks": tasks,
            }
        )
    if profiles.keys() != WORKSHOP_GUIDES.keys():
        raise ValueError("Incomplete desktop workshop guides")
    return {
        "workshops": sets,
        "paired": DRAWING_GUIDE,
        "notes": NATIVE_HINTS,
        "profiles": list(profiles.values()),
    }
