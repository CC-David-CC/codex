# SolidCraft Workshop

[Download the workshop](SolidCraft-Workshop.zip?raw=true) · [Read the assembly guide](Shuttle-guide.txt) · [Read the drawing guide](Span-guide.txt)

Unzip the whole folder and open `Workshop/index.html`. Turn the wheel, watch the carriage move, and compare the position and velocity curves with the samples from SolidCraft. The preview runs offline in the browser. It includes a plan view for systems without WebGL 2.

![Shuttle assembly at a quarter turn, with the carriage at 70.200 mm and the position curve beside it](preview.png)

## Use the desktop editor

Copy a starter from `Workshop/Projects` into an empty working folder. Keep the supplied files for comparison. Use the desktop SolidCraft profile for the two QCodex tasks below. In the workshop you can copy either the request alone or the request with a worked guide. The WebOS editing menu has fewer commands and does not run these assembly and drawing workflows.

### Shuttle

> Open Shuttle.sc in SolidCraft. Check the parts list and the joints for problems. Play the saved motion study to its quarter turn and check for interference there. Save that pose as My turn.sc, keeping the source unchanged. Verify the carriage centre X in the saved copy. Report the number of parts, joint conflicts, any interference and the measured X in millimetres.

Compare with `Quarter turn.sc`. The four components have three revolute joints and one slider. The link is 72 mm long and the wheel pin is 16 mm from the axis. At 90° the expected X is √(72² − 16²), or 70.199715 mm. From the start at 88 mm, the change is −17.800285 mm. Check the centre in world coordinates. The placement matrix reports the displacement.

### Span

> Open Span.sc in SolidCraft and review its saved drawing. Check the sheet and the dimensions. If the drawing passes, export the existing sheet as My review.pdf. Keep the source unchanged. Give the verified hole centre distance, overall length and width in millimetres and confirm that the dimensions were drawn in the PDF.

Compare with `Span.pdf`. On the A3 sheet both 8 mm holes have a callout. The centre distance is 60 mm. The plate is 112 × 44 × 8 mm. The 2:1 sheet scale leaves the dimension values in model units. Document identifiers may vary between exports.

## Repeat the checks

Use Python 3.11 or later in this directory. The first command checks the archive, all embedded downloads, the recorded poses and the sampled trace. The second also uses your installed CLI in a temporary folder. It rebuilds the assembly from the 48 commands in `recipe.json`, verifies saved poses, checks the drawing and exports a fresh PDF. Replace the path with your trusted local executable.

```sh
python3 -I verify.py
python3 -I verify.py /path/to/solidcraft-cli
```

The native study ran on Linux desktop 0.77 and 0.78 at every integer degree from 0° to 360°. All four candidate pairs were checked at each position. No interference was found at these discrete poses. The verifier replays the quarter turn and checks the recorded series. A sampled study cannot certify continuous clearance.

The following results are individual QCodex runs with the supplied guide on the two Linux builds. Each cell counts successful SolidCraft MCP calls. Every guided run completed without a rejected call and produced a separately verified file.

| Exercise | 0.77 background | 0.77 linked | 0.78 background | 0.78 linked |
| --- | ---: | ---: | ---: | ---: |
| Shuttle | 11 | 11 | 11 | 11 |
| Span | 9 | 11 | 12 | 11 |

Two additional 0.77 runs without the worked guide produced correct files after command errors. The assembly run skipped the explicit joint-list inspection. These observations describe the tested requests and model, with no guarantee that a new run will follow the same sequence.
