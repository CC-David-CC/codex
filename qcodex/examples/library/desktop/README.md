# Desktop guide preferences

[Download Craft Practice](Craft-Practice.zip) for 17 desktop editors. Extract it and open `Craft Practice/index.html`. Try a request, change one part and check your saved work offline. [Browse the 34 requests](practice) or [check the live KSU results for the linked exercises](linked-testing.md). To verify a checkout and the archive together, run `python3 -B check_practice.py` from this folder.

In the Linux example profile, run `qcodex-examples --practice` to open the exercises. You can also choose **Try both requests** in a starter example. The local viewer serves a verified copy of the pack. It has no access to your project folder. Only the files you select go into the checker, which runs in your browser.

## Follow the steps in a linked Linux editor

In the compact Linux viewer, expand **Tool steps** under a request. Review the numbered calls and choose **Copy request with steps** for the longer version. You can still choose **Copy request** for the short version. The extra text goes only into the message you paste. Your saved guide and other sessions stay the same.

Start in a fresh folder for each attempt. Put any starter file there and check which window is linked before pasting. Both attempts use the same output names. Check the saved result for extra objects or missing edits. A successful save alone cannot tell you whether the content matches the request.

If the editor reports that a request was withdrawn before it ran and is safe to resend, bring the window to the front, wait for it to draw and repeat only that call. For any other timeout, inspect the document and saved files before repeating an edit. Starting the exercise over in the same folder can overwrite a good result.

The portable pack and signed desktop release use the short requests. The optional [tool steps](linked_steps.js) describe the compact Linux menus. The local viewer loads the supplement only when its checksum matches the release. See [how to check the menu and try a request](linked-testing.md#check-a-linux-build).

## View the instructions

Under **Prefills**, open a guide and expand **Full desktop instructions with this guide** to see the text for that selection whenever it differs from the public guide. This includes the compact tool names and the notes used by the Linux launcher. The public guide download, version and recorded reuse measurements stay tied to the original text. A full tool menu, a private instruction override or another launcher can change what the model receives.

[Try Sea Glass](texturecraft/Sea-Glass) in TextureCraft 0.7.4 and MaterialCraft 0.5.1. Start with the teal material, soften the reflection and keep both finishes editable. A third project adds an amber layer. [Download the workshop](texturecraft/Sea-Glass.zip), extract it to a new folder and open `index.html`. You can compare the renders and check your own projects offline. See [tested requests and file types](texturecraft) for the native checks, QCodex runs and local model results.

[Convert a PDF into an editable 2D drawing](cadcraft). Compare a vector page with a traced scan, check the actual size and edit a revision label in CADCraft.

[Continue from a PDF to an editable SolidCraft sketch](solidcraft/from-pdf). Separate drawing geometry from labels, preserve holes and optionally extrude a part.

[Open the SolidCraft Workshop](solidcraft/workshop) for a moving four-part assembly and a dimensioned drawing. Both desktop exercises include editable designs, QCodex guides and a repeatable offline check.

[Practice with two unsaved SolidCraft designs](solidcraft) using an optional Linux MCP profile. The exercise includes six reference designs and a local test.

Open **QCodex Examples** and choose **Manage**. Pick a public guide for an app or select **No guide**. Choose **Apply to QCodex**. The next session for that app uses your choice. You can also select CADCraft and SolidCraft together for the PDF workflow below. Existing chats and account settings stay as they were. The offline ZIP can also export a profile.

Installed Ubuntu shortcuts include these commands.

```sh
qcodex-examples --manage
qcodex-examples --list
qcodex-examples --import qcodex-guides.json
qcodex-examples --reset
QCODEX_GUIDE=solidcraft.orbit qcodex-solid
QCODEX_GUIDE=off qcodex-word
```

A starter guide is the default for a single Craft app. An explicit choice in the environment takes precedence over the saved selection. The launcher skips these optional guides for `--no-examples`, `--full-tools`, and existing custom developer instructions. The compact menu can add a short tool hint after the chosen guide. A guide cannot install an app. DiaCraft appears in the library even when a launcher has only the 17 primary Craft shortcuts.

The original SolidCraft exercises show the version they were prepared for. You can use them with newer editors. The desktop prompt keeps the example version separate from the version of the connected editor. Your saved selection and the public example files stay the same.

## Try a SolidCraft workshop

[Prism](solidcraft/prism) uses SolidCraft 0.79. Start with a fresh copy of Prism.sc. Open the workshop page to try the dial, change its diameter, inspect the section and see how the power supply affects the motor warnings. [Try three variations](solidcraft/prism-checks.md) to check the timing, supply and output name.

```sh
QCODEX_GUIDE=solidcraft.prism qcodex --app solid
```

The compact SolidCraft adapter labels successful `motion.motor_check` replies with `supply_accepts_regeneration` and `warning_count` when the request specifies a supply. It preserves the engine's values and warnings. With the unmodified starter, expect zero warnings for a supply that accepts energy and one for a supply that rejects it. To check the extra starting-angle warning, copy `Reference/Apricot.sc` into a separate empty folder as `Prism.sc` and repeat the power exercise. The drive starts at zero even though the file is at 45°. Expect one warning in the first run and two in the second. Passing motor limits does not resolve either warning.

### SolidCraft 0.78 workshops

[Meridian](solidcraft/meridian), [Cove](solidcraft/cove) and [Atlas](solidcraft/atlas) each include a complete guide. Start in a new folder containing just the starter design. Use one of these commands with the matching 0.78 Linux profile.

```sh
QCODEX_GUIDE=solidcraft.meridian qcodex --app solid
QCODEX_GUIDE=solidcraft.cove qcodex --app solid
QCODEX_GUIDE=solidcraft.atlas qcodex --app solid
```

The command uses that workshop’s exact instructions once. Your saved choice stays the same. For repeated practice, select the project under **Manage → SolidCraft** and use **Apply to QCodex**. The next SolidCraft session will use that project’s guide. Switch back to the starter when working on another project. A different account can choose its own guide.

The shared CADCraft and SolidCraft command still uses the PDF guide when both apps have guides enabled. To use a worksheet with an installer that lacks the guide selector, choose **Copy guide and request** in the workshop and paste it into a new SolidCraft session.

## Look up a workflow

Choose **Workshops** in Examples or Prefills. Each task shows the input to copy, the exact terminal command, the request and the expected result. Expand **Desktop instructions** to check your selection. Extra worked examples have their own copy button. Choose **Manage → CADCraft + SolidCraft → View paired guide** to inspect the shared PDF instructions. Turning either individual guide off also turns off the pair. Existing saved choices carry over.

## Use CADCraft and SolidCraft together

The compact desktop launcher also recognizes one two-app workflow. Start `qcodex --apps cad,solid` in the folder with your PDF. The same guide applies with the app names reversed, or with `--headless` after the names. It walks QCodex through scaling a PDF, keeping text editable, saving a DXF and checking a separate SolidCraft drawing when requested. [Try the combined exercise](solidcraft/from-pdf/Both%20apps.txt).

The pair uses a shared guide in place of the two individual examples. Choosing **No guide** for either app, setting `QCODEX_GUIDE`, using `--no-examples` or `--full-tools`, or supplying your own instructions skips it. Other combinations keep their existing behavior.

## Local scope

The desktop view starts on loopback at a temporary address and closes after 30 minutes without a request. Apply writes a validated JSON selection to the user's QCodex configuration folder. Only IDs, releases, digests and disabled entries are stored. The manager has no access to a KSU administration endpoint. It does not send model requests or create shared inference caches. The launcher adds the selected, release-checked text to the new session. This version handles short instructions and checks the UTF-8 byte size before passing them on the command line. It does not implement a 400,000-token transport.

## Check dimensions before importing a PDF

[Download Check a PDF](cadcraft/Check-a-PDF.zip) or [read the four examples](cadcraft/Check-a-PDF/README.md). Extract the ZIP and open `index.html`. The local checker compares your DXF to the example on the device. Choose Desktop or WebOS to see the corresponding request and file paths.

For a CADCraft package with matching editor and CLI support for `printedScale` and `expectedSizeMm`, run `python3 desktop/prepare.py --checked-pdf` from the library folder. The tested [CADCraft build](https://github.com/CC-David-CC/cadcraft/commit/e9ea6fa9ae80eaadf6db6933e1dc5c299e4678d3) supports both. This option prepares the CADCraft guide, the shared CADCraft and SolidCraft guide, the local preview and the guide download together. Existing preferences still apply. The ordinary package command below keeps numeric scaling for older engines.

> Convert page 2 of Both.pdf to an editable drawing in millimetres. The print scale is 1:2. Check the 120 × 60 mm outline before importing. Change only REV A to REV C. Save as Bookcase.dxf, reopen it and report the size and number of editable labels. Leave the PDF unchanged.

A 1:2 plot represents a part twice the size shown on paper. For that example, QCodex sends `"printedScale":"1:2"` and `"expectedSizeMm":[120,60]` together. CADCraft looks for a closed polyline or circle with the requested width and height before adding anything. It allows rounding of up to 0.05 mm or 1% on each axis, whichever is smaller. This verifies an outline. Check the intended part, holes and notes after opening the saved drawing.

For an image-only page, the guide stops before saving. A scan needs tracing for geometry and text recognition for labels. Compare any reconstruction against a known dimension.

## Packaging and verification

Use Python 3.11 or later. From the parent library directory run `python3 desktop/prepare.py`. This verifies the shipped ZIP and assembles `build/desktop/` with the manager, launcher helper and public guides. Run `build/desktop/guide_manager.py --manage` to preview it locally.

For a matching Linux Craft launcher build, stage the contents of that directory beside `launch.py`. In that staging folder, apply [the optional launcher hook](launch.patch) and install a command named `qcodex-examples` pointing at `guide_manager.py`. Keep the pinned app versions in sync with the guide versions. The helper expects the Craft launcher's `-c` configuration interface and the registered server names for the local menu. The signed desktop installer has a separate release process.

### Check the visible result

[Seven linked editor examples](linked/README.md) add optional checks for the active file and visible result. The Welcome title in EffectCraft, for instance, starts outside the frame. The linked example shows how to bring it into view after reopening the composition.

### Keep a budget in one GridCraft workbook

The linked budget checks B4 before saving and again after opening the file.
It follows the same workbook even if another window takes focus. On earlier
editors, match the index and title from `new_workbook` in `list_windows`
and use the row’s integer `doc` for `$doc`. An `alreadyOpen` result checks
the open workbook. A separate reader can verify the bytes saved on disk.

For a launcher with the original single GridCraft budget menu, prepare a
matching menu and practice recipe together. From this directory, use a new
output folder and include both files at the same relative paths in the
staged package. The script refuses changed or mismatched examples.

```sh
python3 gridcraft/update_budget.py "$stage" "$stage-budget"
python3 -m unittest discover -s gridcraft
```

### Connect the desktop material editors

The optional Linux Python launcher can locate MaterialCraft beside its registered tools when TextureCraft imports a linked material. Stage the guide and readiness changes first. Apply [the companion patch](materialcraft.patch) to `launch.py` and [the folder patch](material-folders.patch) to `session_paths.py`. Install [material_window.py](material_window.py) beside the launcher with execute permission. The child window uses its own MaterialCraft app list and respects disabled automation. Explicit editor and CLI paths still take precedence over discovery.

To add the comparison tool, apply [the optional menu patch](texturecraft/material-compare.patch) to the staged `craft_mcp.py` and install [material_compare.py](texturecraft/material_compare.py) beside that file. The launcher offers `material_compare` when the registered TextureCraft profile has a MaterialCraft tool and the necessary editor commands. `--no-examples` hides the worked call. `--full-tools` keeps the editor’s native menu.

From this source directory, point `stage` at the trusted staging directory. The merge keeps the existing Swatch exercise and refuses to replace a different material example.

```sh
python3 texturecraft/add_seaglass.py "$stage/recipes.json" "$stage/with-glass.json"
mv "$stage/with-glass.json" "$stage/recipes.json"
python3 check_material.py "$stage"
python3 texturecraft/test_material_compare.py
python3 texturecraft/check_formats.py "$(command -v texturecraft-cli)" "$(command -v materialcraft-cli)"
python3 texturecraft/package_seaglass.py
python3 texturecraft/check_seaglass.py
```

The last test uses Playwright and Chromium. It checks three original projects, altered copies, keyboard controls and the drop area. It runs offline. For a live editor check, follow the [Sea Glass walkthrough](texturecraft/Sea-Glass). In a fresh desktop session use `qcodex-texture`, or `qcodex-all --apps material,texture` for both editors. The browser page reads files you choose locally. The project edits in this exercise run on desktop.

### Wait for the selected tools

A slow editor can miss the first QCodex request even with a 95-second startup timeout. On a Linux launcher with managed Craft sessions, apply [the readiness patch](ready.patch) to the staged `launch.py`. It waits for the apps requested for this session. If an app cannot start, QCodex reports which one failed before sending the request. Leave an explicitly optional server set to `required = false` to allow the session to proceed without it. Approval and file settings stay the same.

Run `python3 check_ready.py /path/to/staged/launcher` against the trusted staging directory. This checks how the launcher sets up each profile without starting an editor or contacting a model. The [first-request checks](ready.json) used real desktop servers and a local test endpoint with simulated startup delays. They count tools present when the request was sent. The separate app workshops check whether those tools perform the requested edits.

For source tests, run both builds in the [library README](../README.md), then run the following in this folder.

```sh
python3 -m unittest -v test_guides
python3 check_manager.py
```

The browser check needs Playwright with Chromium. It applies an Orbit guide, disables a WordCraft guide, starts a fresh view, confirms the chosen launcher arguments, exports a profile and tests the reset at four widths. All writes use temporary settings folders.
