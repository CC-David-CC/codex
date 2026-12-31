# Check a section without changing the design

Get [Tide in the examples archive](../../QCodex-Examples.zip?raw=true). Copy `Examples and Prefills/studio/Tide/Tide.sc` into a fresh project folder. Use the [optional desktop profile](README.md). It adds a check for incomplete results from the SolidCraft section tool. The signed installer and the browser do not include this check.

## Try it

> Open Tide.sc. How much material does a horizontal plane cut at Z = 6 mm and at Z = 20 mm? Give the results in square millimetres. Explain what was measured and leave the design unchanged.

The floor ends at 5 mm. Both planes cut only the four walls. Each finger joint fills the corner with a tooth from one wall or the other. There is no clearance. You can check both totals by subtracting the inside rectangle from the outside one.

**112 × 74 − 102 × 64 = 1,760 mm²**

| Cut | SolidCraft measured | Bodies omitted by SolidCraft | Independent check |
|---|---:|---|---|
| XY at 6 mm | 1,120 mm² | Left and Right | 320 mm² each, giving about 1,760 mm² |
| XY at 20 mm | 740 mm² | Front and Back | 510 mm² each, giving about 1,760 mm² |
| XY at 2 mm | 7,648 mm² | Left and Right | 8,288 mm² including the floor |
| XZ at 56 mm | 950 mm² | None | Complete native result |
| XZ at 2.5 mm | 4,739.43 mm² | Left and Right | Unknown total. Those sections have multiple fingers. |

Try the last two cuts as a separate request. For the first, check 510 mm² of floor plus two walls of 220 mm² each. For the last, the assistant should explain which bodies were missed and leave the total open.

## How the check works

Ask for a single measurement with the `execute` tool. Replace the coordinate and plane for your part.

```json
{"command":"inspect.section.measure","params":{"plane":"XY","at":20}}
```

Always inspect `unmeasured`. When it has entries, `area_mm2` describes only the bodies measured successfully. The [desktop adapter](solid_sections.py) preserves the original fields, flags the result as partial, and attempts a separate estimate for the missing bodies. The full tool set, batches and a direct CLI call return the native fields alone.

For a closed solid made of rectangular layers, the adapter reads the edges that cross each layer and checks the rectangle they form. It verifies the integrated volume and the surface area, including the steps between layers, against the measured solid. It also checks that the design did not change during these reads. It makes no edit and uses no undo step.

If any omitted body fails validation, there is no estimate. Curved shapes, diagonal cuts, cuts near a change of layer, incomplete edge lists and more than eight missing bodies are outside the check. The estimate counts each body separately. If solids overlap, the overlap contributes once per body. For a critical dimension, check the original geometry.

## Verify locally

From this folder with Python 3.11 or later, run the following commands. Use the matching desktop application beside the CLI for the optional Linux window check.

```sh
python3 -B test_solid_sections.py
python3 -I check_sections.py /path/to/solidcraft-cli /path/to/Tide.sc
python3 -I check_sections.py /path/to/solidcraft-cli /path/to/Tide.sc --show
```

The verifier uses a temporary copy and checks the revision, history and source bytes. [Recorded checks](section-checks.json) cover 13 cuts on 0.77 and 0.78 and seven model trials on 0.77. One of the seven trials needed a retry. QCodex initially sent `inspect_design` as an engine command, then called the named MCP tool successfully.
