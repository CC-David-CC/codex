# Cove for SolidCraft 0.78 and CADCraft

Explore how two bends change a sheet. The same parameter raises both sides of this desk tray, with the base and holes held in place. Open `index.html` in the extracted folder to switch between a SolidCraft rendering and a dimensioned preview of the exported DXF.

[Starter](Cove.sc?raw=true) · [QCodex guide](Guide.txt) · [Request](Try-it.txt) · [Taller model](High.sc?raw=true) · [Flat drawing](High.dxf?raw=true) · [Bend table](High.csv?raw=true)

| Folded | Flat |
| --- | --- |
| ![Cove with 26 mm sides](High.png) | ![Cove with the 26 mm sides unfolded](High-flat.svg) |

## Run the example

1. Put a copy of `Cove.sc` in an empty folder and open QCodex there with the SolidCraft 0.78 desktop profile.
2. Supply the text of `Guide.txt` as instructions. Send the request in `Try-it.txt`. Expect a new SolidCraft project, DXF drawing and CSV bend table. Check that the original is intact.
3. Inspect the new project in SolidCraft, the drawing in CADCraft and the table in your spreadsheet app. Compare the files to the three supplied High references.

| Check | Cove | High |
| --- | ---: | ---: |
| Side height | 18 mm | 26 mm |
| Folded footprint | 164 × 92 mm | 164 × 92 mm |
| Flat sheet | 164 × 122.283 mm | 164 × 138.283 mm |
| Hole count | 3 | 3 |
| Bend lines | 2 | 2 |
| Allowance per bend | 3.142 mm | 3.142 mm |

Each side gains 8 mm. The flat sheet grows by 16 mm. This model uses a 1 mm inside radius, a 2 mm sheet and a K factor of 0.5. Multiplying the 90° bend angle in radians by the neutral radius gives an allowance of π/2 × (1 + 0.5 × 2) = π mm per bend.

Check the CUT layer for three circles of diameter 12 mm. The BEND_UP layer has two 164 mm lines. The OUTLINE layer has four straight sides. The labels and red dashes in the preview make the geometry easier to read.

## Run the checks

Use Python 3.10 or newer. From the extracted folder, the first command checks the geometry in the two DXFs and the CSV data. Pass paths to trusted CLI programs to test both applications. The last command checks the three matching files in your own output folder.

```sh
python3 verify.py
python3 verify.py --solid /path/to/solidcraft-cli --cad /path/to/cadcraft-cli
python3 verify.py --solid /path/to/solidcraft-cli --cad /path/to/cadcraft-cli --result /path/to/High.sc --rail 26
```

The full check also rebuilds the project from `Build.json` at three heights and verifies the folded volume against the flat sheet with the holes subtracted. For another trial, request 22 mm sides. Look for a 130.283 mm flat depth. Use an empty destination folder for each trial.

This exercise covers a single sheet with two parallel straight bends. A passing result applies to this shape. It does not validate curved seams, crossing walls or perforations across a bend.
