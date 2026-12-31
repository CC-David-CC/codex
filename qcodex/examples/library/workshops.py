"""Build desktop practice sets from reviewed local ZIPs and the launcher's own text."""

import io
from dataclasses import dataclass
from hashlib import sha256
from pathlib import Path, PurePosixPath
from zipfile import ZipFile

from desktop.public_guides import DRAWING_GUIDE, NATIVE_HINTS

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
    preview: bool = True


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
            output[preview] = (path.parent / "preview.png").read_bytes()
        tasks = []
        for task in spec.tasks:
            if task.source and not files[task.source]:
                raise ValueError(task.source)
            editor = task.editor or spec.apps[0]
            tasks.append(
                {
                    "title": task.name,
                    "input": task.source,
                    "command": COMMAND[editor],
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
    return {"workshops": sets, "paired": DRAWING_GUIDE, "notes": NATIVE_HINTS}
