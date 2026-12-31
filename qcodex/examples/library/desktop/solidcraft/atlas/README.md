# Atlas · a 100-drawer cabinet in SolidCraft 0.78

Open [the comparison page](index.html) in the extracted folder. Switch between the full cabinet and the working drawers, choose Maps or Prints and compare the starter with the saved result. The preview uses six SolidCraft renders and needs no server. For editing, use the SolidCraft **desktop** tools in QCodex with SolidCraft 0.78. A request goes to your configured model service.

[Starter design](Atlas.sc?raw=true) · [Guide](Guide.txt) · [Maps request](Try-it.txt) · [Prints request](Switch.txt) · [Rebuild script](Build.json) · [Checker](verify.py)

| Maps opened by 72 mm | Prints opened by 48 mm |
| --- | --- |
| ![Left amber drawer forward, right drawer closed](Maps-72-Drawers.png) | ![Right amber drawer forward, left drawer closed](Prints-48-Drawers.png) |

## Try both tasks

1. Put a copy of `Atlas.sc` in an otherwise empty working folder. Leave the supplied result files here for comparison.
2. Start QCodex for SolidCraft in the working folder, linked to the editor or in the background. Paste the guide as instructions, then send one of the two requests. The comparison page also has a combined copy button.
3. Open the new file in a separate session and check the two sliders. Saved views **Cabinet** and **Drawers** show the whole model and its centre. Repeat with a fresh starter for the other request.

If you move a slider by hand, choose **Capture Position** when you save to keep the new position. **Revert** puts it back. QCodex can save the pose directly. The checker accepts both save formats and checks the last capture against the requested distances.

| File | Maps travel | Prints travel | Maps tip Y | Prints tip Y | Remaining travel on the open drawer |
| --- | ---: | ---: | ---: | ---: | ---: |
| [Atlas.sc](Atlas.sc?raw=true) | 0 | 0 | −14 | −14 | Both can move 96 |
| [Maps-72.sc](Maps-72.sc?raw=true) | 72 | 0 | −86 | −14 | 24 |
| [Prints-48.sc](Prints-48.sc?raw=true) | 0 | 48 | −14 | −62 | 48 |

All distances are millimetres. Both amber drawers use one shared component definition. Move a single occurrence by driving its joint. Editing the definition would change both drawers. The first amber drawer is `Index:1` on the Maps slider. The second is `Index:2` on Prints. Each slides along negative Y. The foremost point of each pull starts at −14, so its Y coordinate equals −14 minus the travel.

## Exercise the assembly

The case is grounded. The 11 shelf boards, 90 dividers and 98 teal drawers are rigidly attached. Only the two amber drawers can move. This gives 202 placements, 199 rigid joints, two slider joints and 505 closed solids.

In a copy of the starter, play the **Lookup** study. Both drawers start closed. Step 6 opens Maps fully, step 12 opens both, step 18 leaves only Prints open and step 24 returns both to zero. Playing a study changes the working pose. To keep a requested result, run collision checks without applying a study pose to that file.

## Check a saved copy

The included checker needs Python 3.10 or newer and `solidcraft-cli` 0.78. Keep the extracted folder together and run from it. The first command checks the included Maps reference. The other two check your own copies. Replace the paths with your result locations.

```sh
python3 verify.py
python3 verify.py --result "/path/to/Maps-72.sc" --maps 72 --prints 0
python3 verify.py --result "/path/to/Prints-48.sc" --maps 0 --prints 48
```

On Windows use `py -3` for Python. If the CLI is outside your search path, add `--solid` and the full path to the executable. The checker works on temporary copies, checks the starter checksum, asks a fresh process to reopen its own test save and verifies that the two inputs are unchanged. Add `--source` with the path to your working starter to check its checksum too.

The checker validates the bill of materials, all 505 body bounds, joint limits, five test drives including both stops, 202 positions and orientations at each of 25 poses, and 13 pairs for interference. It measures the 1 mm shelf gaps and 2 mm divider gaps. It also checks conservative bounds for each moving solid across the straight 96 mm stroke. The sampled interference test alone cannot prove clearance between samples. This is a kinematic example with no load or manufacturing assessment.

To build the starter again in a new file, run the following command in the example folder. A fresh save can have different internal metadata. Keep the supplied starter for the checksum test.

```sh
solidcraft-cli run Build.json --param-check strict --save Rebuilt.sc
python3 verify.py --result Rebuilt.sc --maps 0 --prints 0
```
