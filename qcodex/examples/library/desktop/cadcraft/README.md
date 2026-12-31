# From PDF to editable CAD

[Download the workshop](PDF-to-CAD.zip?raw=true) · [Open the PDF](Shelf.pdf) · [Try the conversion](Try%20this.txt) · [Test the scan](Try%20the%20scan.txt)

[Try your own file](More%20PDFs/Your%20own%20PDF.txt) · [Four more worked examples](More%20PDFs) · [Download all four](More-PDFs.zip?raw=true)

[Continue in SolidCraft](../solidcraft/from-pdf) to put the linework and labels in separate sketches, edit the revision and prepare a profile with two openings.

Unzip the whole folder and open `CADCraft - PDF to DXF/index.html`. Compare the actual CAD files at the same magnification, zoom into the corners, and copy a prompt for QCodex. To try an existing vector PDF in the browser, use [standalone CADCraft](https://ksu.codes/cadcraft/index.html).

![Side by side comparison of the vector and raster routes](preview.png)

## Bring your own drawing

If the scale is unknown, keep **Scale factor** at **1** and label the result uncalibrated. Give QCodex the file name, the page and your units. To restore a known 1:2 plot to actual size in the same units, specify **Scale factor 2**. Verify the size of a real feature on each axis with the distance tool. A title block can describe a different scale than the PDF you received.

[More PDFs](More%20PDFs) includes a two-page document, a rotated drawing, notes from a word processor and a CAD plot whose labels are already outlines. Each has an editable DXF reference and a request to try. These separate downloads leave the original workshop unchanged.

## Start with a vector PDF

1. Use a new metric drawing in **desktop CADCraft**. Choose **File → Import PDF…** and open `Shelf.pdf`.
2. Choose **Page number** 1, **Scale factor** 2 and an insertion point of (0, 0). Keep text, filled shapes and line widths enabled. Click **Import Page**. This sheet was printed at 1:2. A factor of 2 restores full size.
3. Select the plate outline. Its opposite corners are (46, 92) and (166, 152) mm. The spans should be **120 × 60 mm**. Check the geometry independently of the printed dimensions. The outside rectangle encloses 7,200 mm² before subtracting the holes.
4. Save a new DXF. Edit the text **REV A** to **REV B** and save a second file. Reopen both, select a line and edit the text to confirm the contents remained editable.
5. For a second change, move the upper horizontal divider from Y = 188 to Y = 190 mm. Compare your work with the supplied DXF and DWG files.

### Check the holes against the drawing

For a close-up, select **Hole** in the comparison. In CADCraft type `MEASUREGEOM`, press Enter and choose **Radius**. Pick the curved edge of a hole away from the centerlines. Repeat for the other hole. Read the diameter in the result. A print can have the right label at any scale.

| Import of page 1 | Plate outline | Diameter of each hole | Printed annotation |
| --- | --- | --- | --- |
| Scale factor 1, uncalibrated | 60 × 30 mm | 6 mm | DIA 12 |
| Scale factor 2, full size for this sheet | 120 × 60 mm | 12 mm | DIA 12 |

The workshop verifier checks the outline, both hole positions, the four arcs of each opening, and all eight editable labels. It uses the saved geometry and CADCraft's radius measurement. It is specific to the supplied example.

To compare the two sizes, save a separate unedited page 1 import at scale factor 1 as `Paper.dxf`. Keep **REV A** on this copy. Use `python3 -B verify.py --paper Paper.dxf` to check the paper-size drawing or add the path to your full-size **REV B** drawing after it to check both.

For a different drawing, use its own scale and units. A resized print, a cropped drawing and multiple views may need separate calibration. Verify a known dimension in each direction. A PDF may include outlined letters, scans, masks and substituted typefaces. Rebuild exact circles, dimensions and constraints when the job requires them. The printed numbers in this example are regular text.

## Use desktop QCodex

Copy only `Shelf.pdf` into a fresh project folder. Open the CADCraft QCodex profile in that folder and paste `Try this.txt`. Compare your result with `Reference/Shelf-plan.dxf`. Then use `Try the scan.txt` in another session. Page 2 should be identified as an image. That test should leave the PDF alone and save nothing.

If a linked editor cannot resolve a relative PDF filename, give it the full path. The tested personal Ubuntu profile resolves the nested import path against the project directory. The signed Ubuntu beta.5 launcher required an absolute input path when the linked editor ran in another directory.

## In a browser

Open [standalone CADCraft](https://ksu.codes/cadcraft/index.html) and choose **File → Import PDF…**. This build opens the first page at paper size. For this particular sheet, the untouched imported outline is 60 × 30 mm. With only this import in the active drawing, enter each command separately and press Enter.

```text
qselect {}
scale {"base":[0,0],"factor":2}
zoom e
```

Save to download the DXF. Confirm the scale before editing. Use desktop CADCraft for the page and scale controls. In the embedded WebOS account window, the PDF picker is unavailable and the QCodex menu has no PDF import action.

## Why page 2 is different

CADCraft detects the image-only page and reports no editable vectors. In this exercise we used PDFCraft to extract page 2 and render it at 170 dpi, then **VectorCraft → Image Trace → Outline** to trace the strokes. PDFCraft's **Editable** OCR output provided visible text. The usual searchable PDF has an invisible text layer that the CAD importer skips.

The scan result combines the lines and text at the original 1:2 plotting scale with the same factor of 2. We removed duplicate paths in the four labelled regions and a stray question mark where the original has a square. **Those selections belong to this sample only.** For another plan inspect the image and choose each region separately.

| File in Reference | What to inspect |
| --- | --- |
| [Shelf.dxf](Reference/Shelf.dxf) | 14 lines, three closed polylines, eight editable text objects and a hatch. REV A. |
| [Shelf-plan.dxf](Reference/Shelf-plan.dxf) | The QCodex result. REV B, same geometry. |
| [Revised.dxf](Reference/Revised.dxf) and [Revised.dwg](Reference/Revised.dwg) | REV B and a divider moved up 2 mm. |
| [Trace.dxf](Reference/Trace.dxf) | 39 traced objects on Trace_review and 11 text fragments on OCR_review. Toggle each layer to see the separation. |

The trace covers about 119.995 × 59.992 mm on this clean synthetic scan. Its edges have extra vertices and the holes are approximate. The original rectangle has a 360 mm perimeter. The trace has a perimeter of about 363.51 mm despite the similar size. Treat a trace as a starting point for review. Accuracy on an arbitrary scan will vary.

[See the desktop conversion checks](checks.json) for the two sample scales, both editor modes, the recovered text lookup and three cases where saving would give the wrong result.

## Repeat the offline checks

Open the supplied drawings directly if you do not use command-line tools. Optional tests use Python 3.11 or newer. The first command requires CADCraft, the second also checks your saved file, and the third uses all three command-line tools and the ocrs models.

```sh
python3 -B verify.py
python3 -B verify.py /path/to/Shelf-plan.dxf
python3 -B trace.py --out Rebuilt.dxf
```

Use `verify.py --cli /path/to/cadcraft-cli`, or the `--cad`, `--pdf` and `--vector` options on `trace.py` if they are outside your PATH. The optional scan check accepts only the supplied sheet and writes to a new filename. Check OCR availability with `pdfcraft-cli run ocr_status`. Some packages omit the models. The PDFCraft source task `cargo xtask models` prepares the matching files with their credits. PDFCraft looks in `models` beside its executable or in `PDFCRAFT_MODELS`.

Tested on Ubuntu with CADCraft 0.22.1, PDFCraft 0.24.0 and VectorCraft 0.25.3. The supplied drawing is an original practice piece. No model files or account data are in this archive.

## Desktop integration and checks

[View the final test cases](checks.json). The four recorded vector conversions used an ordinary hosted QCodex model with the CADCraft tools, twice with the linked editor and twice in background sessions. Each run reopened the same saved geometry with the new revision. The scan exercise records one expected no-vector refusal per mode. Earlier development attempts included an incorrectly scaled drawing and incomplete replies. They informed the metric start, scale and verification steps in the current example. These exercises cover this sample, and model responses may vary.

The optional Linux menu includes a [project-path patch](project-paths.patch) for the shared Craft profile's `session_paths.py`. It handles the filename inside `execute` for PDF import and related file operations. It preserves absolute paths, object handles and explicit project-only roots. The patch targets the combined desktop profile. Leave the separate SolidCraft-only adapter unchanged.

Example CLI import for this sheet, from a folder containing a copy of the PDF, with a fresh output name.

```sh
cadcraft-cli run --metric --cmd 'pdfimport {"path":"Shelf.pdf","page":1,"scale":2,"text":true,"fills":true,"lineweights":true}' --save New-plan.dxf
```
