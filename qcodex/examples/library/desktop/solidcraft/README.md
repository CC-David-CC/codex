# SolidCraft desktop examples

[Check two older designs before resizing](upgrade-review) · [Download the designs and offline checker](Upgrade-review.zip?raw=true). Compare saved and rebuilt shapes, spot a stale fillet pick and verify the rounded edge after a second resize.

[Download Atlas for SolidCraft 0.78](Atlas-0.78.zip?raw=true) or [read the cabinet project](atlas). Use one of two sliders among 100 drawers. Check the saved positions, clearances and motion study. [Desktop and preview checks](atlas-checks.json)

[Download the Meridian workshop](Meridian-0.78.zip?raw=true) or [read the SolidCraft 0.78 lesson](meridian). Stretch a coil, check two saved measurements and compare the result from three angles. Use 0.78 for this project so the measurements survive a save.

[Turn a PDF into a drawing, then a SolidCraft sketch](from-pdf). Download the DXF, three editable designs and the offline checker.

[Check a cross-section without editing the design](SECTIONS.md). Try two cuts through a finger joint and see when the measurement leaves out a wall.

[Download the Cove workshop](Cove-0.78.zip?raw=true) or [read the sheet metal example](cove). Raise the sides of a desk tray in SolidCraft 0.78, compare the DXF in CADCraft and check both rows of the bend table.

## Two tiles, one title

[Open the SolidCraft Workshop](workshop) for a moving four-part assembly and a dimensioned drawing. Both desktop exercises include editable designs, QCodex guides and a repeatable offline check.

[Download the six reference designs and three practice requests](Two-tiles.zip?raw=true) · [Read the worked example](worked-example.txt)

Use this optional **Linux desktop** profile for a SolidCraft project with multiple unsaved designs. It runs the installed SolidCraft CLI. It leaves the signed KSU installer, the browser tools and other QCodex profiles alone.

## Try it

Start in an empty working folder. Connect the profile described below. Leave the reference files in a separate folder. Ask the assistant to do the following.

> Make a 30 × 20 × 6 mm tile called Harbor. Keep it unsaved. Make a second tile called Harbor that is 10 mm thick and has the same footprint. Show me the first design again. Measure and save it first, then measure and save the second. Let SolidCraft choose both filenames.

Open both saved projects and check them.

| File in an empty folder | Size in mm | Volume in mm³ |
| --- | --- | ---: |
| Harbor.sc | 30 × 20 × 6 | 3,600 |
| Harbor 2.sc | 30 × 20 × 10 | 6,000 |

Each design gets a different document ID even when both titles are identical. The assistant can use `execute` with `document.list` and `document.activate` to find and select an existing draft. Save or measure a particular design with its returned `document_id` in the `document` argument.

The first save uses the launch folder unless you choose a path. An automatic name skips existing entries. Later saves use the current file. A different path is **Save As** and becomes current. Use `file.copy` with the source `path` and a new `destination` to duplicate the last saved version while keeping the current project active. Save pending edits first if you want them included.

**Save all intended changes before ending a background session.** Each background draft lives in an independent native worker. A linked editor keeps its own tabs and undo history. Avoid switching to a raw headless server with unsaved work. The 0.77 and 0.78 raw servers can replace it when creating another design.

## Connect a client

Use Python 3.11 or later and the matching trusted CLI. Configure a separate MCP stdio entry in a test profile. The following example uses absolute paths that you supply. Enable only one SolidCraft entry in that profile.

```toml
[mcp_servers.solidcraft]
command = "python3"
args = ["-I", "/path/to/solidcraft/server.py", "/path/to/solidcraft-cli"]
```

| Option | Effect |
| --- | --- |
| No options | Start in the background with relative saves based on the launch folder. The editor may read and write other files available to the current OS user. |
| `--workspace /path/to/project` | Choose the folder for relative paths. |
| `--project-only` | Start in the background with the CLI's folder restriction. |
| `--show` | Use the matching Linux editor beside the CLI. The window opens on the first actual tool call. Use separately from project-only mode. |
| `--no-examples` | Omit the worked example and recipe hints. Keep the draft behavior. |

These options control the editor. The client's own tool approval settings still apply. The profile supplies the worked example during MCP initialization. A client that omits initialization instructions can use the [same text](worked-example.txt) explicitly.

## Drawings and safe saves

For a DXF, call `import_dxf` with `path` and an optional `title` or `sketch_name`. It creates a new unsaved design. Sketch file paths use the project directory even if the editor is already running elsewhere. To work in an existing SC design use `open` and edit that design.

For `execute` with `command` set to `sketch.inspect`, start with `label_offset` 0 to inspect editable labels or `curve_offset` 0 for geometry and profile counts. Read the next page from `next_offset` until it is null. A line outside the largest outline may still be important. Check its purpose before changing it to construction geometry.

Large all-sketch overviews return counts and identify which sketches were summarized. Large individual text sketches return a label page first and mark the geometry omitted. Set `raw_sketch` to true for the original single-sketch reply. Set `SOLIDCRAFT_MCP_COMPACT=off` to disable automatic summaries. Explicit page requests still work.

Use one page type per call. To turn selected guides into construction lines, start with `sketch.edit` on the drawing, run `sketch.construction` with the verified curve IDs and `value` set to true, then finish with `sketch.finish`. Check the resulting outline, holes and net area before extruding.

After `open`, `new_design` or `document.activate`, you can keep working on that design even if someone brings another tab to the front. Omit `document` for normal edits. For a single call on a different design, pass its exact `document_id` from `document.list`. To switch for subsequent calls, use `document.activate`. Run tab changes separately from batches of edits in the linked editor.

Opening the same SC file again normally returns to its existing tab. This preserves the document ID, pending changes and undo history. For a clean tab the profile also tries to open the saved file in a separate read-only process. Look for `disk_check.status` in the reply.

| Status | What it means |
|---|---|
| `opened` | The reader opened the file without rebuild errors. File size and modification time match the tab's saved copy. Verify the geometry separately. |
| `errors` | The saved design reported rebuild errors. Inspect them before using it. |
| `unsaved` | Your open edits are intact. Save a new copy before checking the latest changes on disk. |
| `unconfirmed` | The file or tab changed, or the reader could not confirm the saved copy. Inspect both versions before saving. |

A file opened after closing its tab can have a new ID. If a tab was closed or an older editor cannot identify a new import, list the tabs again and activate the intended ID. A successful open may carry a `link_warning` in this case. Do not repeat the import. The managed profile checks the import history when an older editor opens a STEP file as an unsaved design.

For one rectangular plate drawn on XY, leave `profiles` out of `solid.extrude` to keep nested circular holes open. Selecting `"all"` fills them. Measure the body before saving and again after reopening. Compact `measure` can attach a read-only `plate_check` to the native dimensions and volume. It compares the volume with net sketch area times measured thickness, checks both end faces and matches the cylindrical walls to the sketch circles. Compare the measured thickness with the requested thickness separately.

The check applies to one simple extrusion from an axis-aligned rectangular sketch in millimetres. A `mismatch` flags a difference from the perforated profile. An `unverified` or absent check leaves the holes unconfirmed. Use the full tools to inspect assemblies, non-circular cutouts, sloped faces and later features. The [workshop verifier](from-pdf/verify.py) independently checks the example saved files.

The managed desktop profile checks save destinations against the open document IDs. Saving the wrong tab over another open design is refused even with overwrite enabled. Select the intended document ID or save to another path. You can still overwrite a closed file with the normal editor permissions.

## Verify

Run from this folder in a development checkout with a trusted CLI.

```sh
python3 -I check.py /path/to/solidcraft-cli
```

The test uses temporary folders. It checks two distinct IDs, invalid titles, title collisions, preservation of an existing file, selection by ID, separate first saves, copy, Save As, fresh reopens and the volumes of all six reference files. It repeats the two-design check with project-only access and with examples disabled. It uses no model or account.

Both 0.77.0 and 0.78.0 passed these checks on Ubuntu. A separate linked-window exercise passed the same two-design checks on both versions. The archive includes tool results from live KSU model sessions on the 0.77.0 desktop profile. A model run can choose different steps. For a design that uses 0.78-only features such as saved measurements, keep editing in 0.78. The original 0.77 release can lose that information on save.
