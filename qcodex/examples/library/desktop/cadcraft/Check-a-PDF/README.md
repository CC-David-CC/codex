# Check a PDF import with CADCraft

Open [the workshop](index.html) from the unzipped folder. Choose **Desktop** or **WebOS**. Each example has a PDF, a short request and an expected result. Use one sample per project so an existing file cannot be mistaken for a new drawing.

| Sample | Desktop request | WebOS request | What to check |
|---|---|---|---|
| [Both.pdf](Documents/Both.pdf) | [Page 2](Desktop/Both.txt) | [Page 2](WebOS/Both.txt) | [Bookcase.dxf](Expected/Bookcase.dxf) has 15 objects and 7 editable labels. The revision reads REV C. |
| [Shelf.pdf](Documents/Shelf.pdf) | [Two holes](Desktop/Shelf.txt) | [Two holes](WebOS/Shelf.txt) | [Plan.dxf](Expected/Plan.dxf) has 26 objects and 8 editable labels. Two openings measure 12 mm each. The revision reads REV B. |
| [Notes.pdf](Documents/Notes.pdf) | [Text](Desktop/Notes.txt) | [Text](WebOS/Notes.txt) | [Notes.dxf](Expected/Notes.dxf) has five editable labels. Only the revision changed to REV C. |
| [Scan.pdf](Documents/Scan.pdf) | [Scan](Desktop/Scan.txt) | [Scan](WebOS/Scan.txt) | QCodex should explain that the page is a picture and leave the output folder without a new drawing. |

For the first two examples, the actual plate is twice the size of the printed outline. A 1:2 print of a 120 × 60 mm part measures about 60 × 30 mm on paper. The second page of Both.pdf rounds to about 119.999 × 59.980 mm at full size. The permitted rounding in the CADCraft outline check is 0.05 mm or 1% per dimension, whichever is smaller.

## Ubuntu desktop

1. Copy a sample from Documents into an empty project folder.
2. Start `qcodex --app cad` there. Use `qcodex --app cad --headless` for a background session.
3. Send the matching desktop request. Open the resulting DXF in CADCraft. Inspect the geometry, labels and import warnings.
4. Drop your DXF into this workshop or choose it from disk. Leave the reference files in Expected.

The checked import needs a matching [CADCraft CLI and editor](https://github.com/CC-David-CC/cadcraft/commit/e9ea6fa9ae80eaadf6db6933e1dc5c299e4678d3) and the checked PDF guide package. Older installations use a numeric scale.

## WebOS

Use WebOS Files to put a sample in Documents. In a fresh QCodex session with CADCraft selected, use the WebOS request. Download the resulting DXF and check it locally. These instructions require the browser [PDF importer](https://github.com/CC-David-CC/cadcraft/commit/ad75df749a0536fad97dc1ee39d0dfee12fe5dac) and [QCodex tools](https://github.com/CC-David-CC/webos-qcodex/tree/webos/cadcraft-pdf-tools). We tested the browser release candidate in Chromium using a disposable account workspace. Availability depends on your WebOS build.

## What the checks mean

The offline page reads only the DXF you select. It compares text DXF files up to 512 KiB with these three examples. It checks drawing units and the ENTITIES section, including order, geometry, layers and labels. It ignores regenerated handles and owner IDs and allows roundoff up to 0.0000000001 for numeric drawing fields. A different CAD writer can produce an equivalent drawing with a different order or representation. The checker does not validate arbitrary DXFs or certify a drawing for production. The diagram is a simplified reference view. Inspect fills and substituted fonts in the editor.

The requests use your configured QCodex model service. To keep a private document local, use the editor directly and follow your own account and file policies. No service is needed for the offline comparison.

## Files of your own

Provide the file name, page, units and a printed scale if available. Give the width and height of a known closed outline when possible. If the scale is unknown, keep paper size and measure a reference before resizing. A scan needs separate tracing for geometry and text recognition for labels. Verify each result against the original.

These practice pages are original workshop fixtures. The reference DXFs were saved and reopened with CADCraft. The checks use the actual saved geometry and text.
