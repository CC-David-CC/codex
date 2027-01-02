# Before you resize an older design

A lid can keep the same volume and face count while its rounded edge moves to the bottom. The two practice files here show how to check a model before trusting an edit. They were saved with SolidCraft 0.79.0. The differences below were reproduced on Linux with 0.80.0.

## Try a review in QCodex

Put copies of [Cut.sc](Cut.sc) and [Lid.sc](Lid.sc) in a project folder. Start the SolidCraft desktop profile there. Try this request in a linked window or in the background.

> After upgrading SolidCraft, can I resize the old features in Cut.sc and Lid.sc? Inspect both. Give each visible part’s overall size in mm, what changed on rebuild, any warnings, and the safest next step. Keep it brief and leave both files unchanged.

The editor version determines which warnings appear. Check the running version in About or with `solidcraft-cli --version`. On 0.79.0 neither practice file showed these warnings.

| File | Outer size in world X × Y × Z | What to look for on 0.80.0 |
| --- | --- | --- |
| Cut.sc | 14 × 8 × 12 mm | Open reports 9 faces saved and 13 rebuilt. The saved body remains visible. Extrude1 found a fallback matching four of five curve relationships. |
| Lid.sc | 36.7 × 110 × 6 mm | Open reports no warning. Inspect the timeline for LidTopRound. The pick is still on the top edge, but its saved name resolves elsewhere. |

When using MCP, retain each `document_id` from `open` and pass it as `document` to `inspect_design`. Match the returned path and read the timeline even if the error count is zero. A single measured body can include `bbox_size_mm_xyz`. For each axis the extent is the maximum coordinate minus the minimum. A board length parameter can differ from the size of its enclosure.

## Try two edits on disposable copies

**Cut.sc**. Change Box1 length to 16 mm. The definition changes, while the visible body stays 14 mm long. Compare the shapes before deciding whether to use **Use Rebuilt Body**. In this exercise the command removes the two entries that kept the saved shape. The visible part becomes 16 mm long and its volume is about 1,533.351 mm³. Undo restores the saved body. Redo switches back. The Extrude1 warning remains. Inspect the selected sketch regions before accepting the cut.

**Lid.sc**. On one copy increase `parting_z` by 6 mm. Check which face is rounded. On a second copy, first edit LidTopRound and select a different point on the same intended straight top edge. Repeating the old point may retain the stale edge name. Confirm the warning cleared, then repeat the resize. Both trials gave 18 faces and about 23,497.934 mm³. Only the second retained the round on top. Verify its location again after saving and reopening.

For this lid, `timeline.inspect` identifies the saved pick. `model.edges` at LidPlate gives the preceding geometry. The checker verifies a straight segment and chooses a point halfway between its midpoint and one endpoint. A chord of a curved edge does not give a reliable pick.

## Run the offline check

Use Linux, Python 3.11 or newer and a trusted SolidCraft CLI. From this folder in the source checkout or extracted archive, run the following command with the path to the executable.

```sh
python3 -I ../check_upgrade.py /path/to/solidcraft-cli
```

The check uses the included desktop MCP adapter and a project-only background process in a temporary directory. It needs no model or account. With 0.79.0 it verifies the two saved designs. With 0.80.0 it also tests both resize paths, checks the fillet faces, saves separate copies, reopens them in a fresh process and changes dimensions again. It removes temporary files and checks that the two originals still match their hashes. Other versions need their own expected results.

A successful geometry check establishes what the editor did. Check any model advice against those observations. In one live test the model recommended reselecting edges in Cut.sc. The measured length changed successfully without that step. The edge-name warning belongs to Lid.sc.

## Source and license

The two project files come from the SolidCraft 0.79.0 regression examples [hairline slivers](https://github.com/tangency-labs/solidcraft/blob/5aa5a2321c2b3c37799ce69174d7ccbf438618ff/examples/regressions/hairline_slivers_between_picked_regions.json) and [fillet on an offset lid](https://github.com/tangency-labs/solidcraft/blob/5aa5a2321c2b3c37799ce69174d7ccbf438618ff/examples/regressions/fillet_saved_on_start_offset_lid_top_edge.json). The example inputs are credited to the SolidCraft contributors under the [MIT license](LICENSE-MIT).
