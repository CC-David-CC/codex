# From a PDF to an editable sketch

[Download the offline workshop](From-PDF.zip?raw=true) · [Open the two-page PDF](Shelf.pdf) · [Use your own drawing](Your%20own%20PDF.txt)

Extract the folder and open `SolidCraft - PDF to sketch/index.html`. Select a stage, zoom into the plate and open any of the editable files. The guide and reference files work offline. The assisted exercises require a working model connection.

[![The interactive guide shows a dimensioned plate, a sheet of labels and four stages of the conversion](preview.png)](From-PDF.zip?raw=true)

## Where to stop

| What you need | Open this file | What to check |
| --- | --- | --- |
| Editable drawing with the original fill | [Plan.dxf](Plan.dxf?raw=true) in CADCraft | 120 × 60 mm, two 12 mm holes, eight text objects and REV B |
| Separate linework and text | [Review.sc](Reference/Review.sc?raw=true) in SolidCraft | 26 curves in Drawing and eight editable labels in Text. Only the revision changed to REV C |
| A clean 2D profile | [Prepared.sc](Reference/Prepared.sc?raw=true) | 14 construction lines, two openings and 6,973.805 mm² of material |
| An optional 3D part | [Plate.sc](Reference/Plate.sc?raw=true) | One editable 6 mm extrusion with two through holes and a volume of 41,842.832 mm³ |

The PDF specifies the plan. We chose 6 mm for the optional exercise.

[See the desktop conversion checks](../../cadcraft/checks.json) for the two sample scales, both editor modes, the recovered text lookup and three cases where saving would give the wrong result.

## Choose the desktop menu

Look at the SolidCraft tools in your desktop client. In QCodex, use `/mcp`. Both menus use CADCraft for the PDF and SolidCraft for the resulting DXF. You need both apps connected. The standalone tools installer needs a separate MCP client.

| Your SolidCraft tools | Request to copy | Linux example launcher |
| --- | --- | --- |
| Compact menu with `import_dxf` | [Both apps.txt](Both%20apps.txt) | `qcodex --apps cad,solid` |
| Full menu with `execute` and `run_script`, without `import_dxf` | [Full menu.txt](Full%20menu.txt) | `qcodex --apps cad,solid --full-tools --headless` |

These commands apply to the Linux example launcher. In another client, select the two native servers and use the full request. Supply absolute paths to the PDF and both outputs when the servers have different working folders. The full request creates an unsaved design, calls `sketch.insert_dxf` and reads just the curve count and label IDs. This keeps the font outlines out of the model response.

Opening a saved file may switch to an existing tab. If the reply says `already_open` or `reloaded: false`, check the file in a fresh process. The independent verifier below works on a temporary copy of your saved file. Keep open documents and their unsaved edits intact.

## Start with just the PDF

Put only a copy of [Shelf.pdf](Shelf.pdf?raw=true) in a new folder. For the compact Linux profile, run this in that folder.

```sh
qcodex --apps cad,solid
```

Paste the [two-app request](Both%20apps.txt). To run without the editor windows, use `qcodex --apps cad,solid --headless`. For a drawing you can keep editing in CADCraft, stop at Plan.dxf. The combined exercise also produces Review.sc with the next revision.

Check both files independently. The plot ratio is 1:2, so 60 × 30 mm on paper must become 120 × 60 mm in model space. Check the DXF uses millimetres and has 26 objects. CADCraft approximates one text run using its Standard font. In Review.sc, confirm 26 curves in Drawing and eight editable labels in Text. SolidCraft skips the hatch. The camera framing can change without affecting the dimensions.

## Start with the paper drawing

Use **File → Import PDF…** in a new metric CADCraft drawing. Choose page 1 and scale 2 for this particular 1:2 sheet. Check a known length on each axis. Change REV A to REV B and save a new DXF. [The CADCraft guide](../../cadcraft) includes the first conversion and a trace of the scan on page 2.

For a different document, check its units and scale first. Separate details may have different scales. Lines can become editable geometry and real text can remain text. Outlined letters usually become curves. A scanned page needs tracing and text recognition. Redraw or verify critical features. Original constraints, hidden geometry and the intent behind dimension labels are not recoverable from the page alone.

## Try the assisted exercises

Start QCodex for SolidCraft in a fresh working folder. Copy in the input file for the step you want. Keep the reference folder separate. You can use each output as the next step's input.

1. [Import the DXF and change a revision](Try%20this.txt) using Plan.dxf.
2. [Prepare the material profile](Prepare%20the%20sketch.txt) using Review.sc.
3. [Make the optional plate](Optional%20plate.txt) using Prepared.sc.

The [Linux example profile](..) supplies the desktop MCP action `import_dxf`. It checks the drawing in the editor before opening a tab, inserts it on XY in a new unsaved design and returns its document ID, sketch IDs, bounds and warnings. Use the returned IDs for subsequent edits. Keep the original DXF because SolidCraft's flat importer skips the sample hatch.

A client using native SolidCraft commands can create a new design and call `sketch.insert_dxf` with `text_sketch` enabled before entering sketch edit mode. Inserting into an active sketch can mix the glyph curves into the linework. The examples here use the desktop tools. A browser session has a different menu.

## Verify the files

Run the following from the extracted folder with Python 3.10 or later and a trusted SolidCraft CLI. The [checker](verify.py) reads temporary copies. It replays the import, changes the revision and verifies the sketches, construction geometry, openings, body, extrusion history, dimensions and volume. It also checks that the input files are unchanged.

```sh
python3 verify.py --cli /path/to/solidcraft-cli
```

To check your own results for this specific drawing, append any of `--review path/to/Review.sc`, `--prepared path/to/Prepared.sc` and `--plate path/to/Plate.sc`. For other drawings, use their own known measurements and inspection criteria.

Developers can run [the complete MCP exercise](../check_drawing.py) from the profile directory with Python 3.11 or later. Both SolidCraft 0.77.0 and 0.78.0 passed on Ubuntu, including a test where the server started outside the chosen project directory.

```sh
python3 check_drawing.py /path/to/solidcraft-cli
```

The ZIP has SHA-256 `a05efc9e21ec10a8e886654e21d53fb5dddfb35eeb923b484e8598cfccccdf86`. The included `SHA256SUMS` lists the individual files.
