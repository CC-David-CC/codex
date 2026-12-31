# Four PDFs, four different results

Try your own file with [this request](Your%20own%20PDF.txt). Keep the original safe. Change the file name, page number and units to match your drawing. The request keeps the page at paper size. If you know the print scale and want actual size, replace the first paragraph with the page, units, scale and target file you need. The request for Both.pdf shows one example. If several views have different scales, check each one separately.

## Practice with a copy

Copy one PDF into a fresh project folder. Open the CADCraft profile in desktop QCodex from that folder. Paste the request from the same row. Save your work outside the Reference folder.

| PDF | Try it | What to check after reopening |
|---|---|---|
| [Both.pdf](Both.pdf) | [Read page 2](Requests/Both.txt) | [Bookcase.dxf](Reference/Bookcase.dxf) has 15 objects, including 7 text items. The note “2 holes Ø 12” survives. Only REV A changes to REV C. |
| [Rotate.pdf](Rotate.pdf) | [Keep the rotation](Requests/Rotate.txt) | [Turn.dxf](Reference/Turn.dxf) is about 59.98 mm wide and 120 mm tall. The 90° rotation and REV A remain intact. |
| [Notes.pdf](Notes.pdf) | [Edit one line](Requests/Notes.txt) | [Notes.dxf](Reference/Notes.dxf) contains 5 text items and no drawn lines. Check the diameter symbol and REV C. |
| [Plotted.pdf](Plotted.pdf) | [Check the outlined letters](Requests/Plotted.txt) | [Outline.dxf](Reference/Outline.dxf) contains 92 lines, 42 polylines and a hatch. There is no editable text. |

The sheet in Both.pdf was made in a drawing program and plotted at half scale. The same sheet was rotated for Rotate.pdf. Notes.pdf was exported by a word processor. Plotted.pdf came from a CAD plot with outlined text. These are original practice sheets.

## What the checks tell you

The outline on page 2 measures 119.9995 × 59.9800 mm after scaling. Its label says 120 × 60 mm. At paper size the same outline is about 60 × 30 mm. The printed dimensions still say 120 × 60 mm. To check the drawing, choose the distance tool and pick two opposite corners. Read the horizontal and vertical differences, ignoring the diagonal distance. Check both axes before relying on imported geometry. Some lettering uses a substituted font. A white background fill was omitted. Converting a PDF does not recreate parametric constraints or the original feature history.

The four [QCodex trials](report.json) used CADCraft 0.22.1 on Ubuntu. Two were linked to the editor and two ran in the background. The 55 calls succeeded, and each saved file matched an independent CLI conversion byte for byte. An image-only page needs a different exercise. See the From PDF workshop for tracing and editable text recognition.


## Repeat the checks offline

The examples work without QCodex. For each PDF choose **File → Import PDF…** in a new metric CADCraft drawing. Set the page and scale from its request. Select the bottom-left insertion point (0, 0). Keep text, fill and line weight import enabled. Revise only the labels named in the request, save a new DXF, then reopen it and check the objects listed above.

With Python 3.9 or later and CADCraft CLI 0.22.1, you can also run the four conversions in a temporary folder.

```sh
python3 verify.py --cli /path/to/cadcraft-cli
```

The verifier checks file hashes, page numbers, metric units, edited notes, actual outline vertices and the objects CADCraft can reopen. It compares the output byte for byte with the Ubuntu 0.22.1 files. Other versions may produce different bytes even for visually similar results. The script uses no model or remote service.
