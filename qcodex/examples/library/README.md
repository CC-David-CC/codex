# QCodex examples and public instructions

**Choose Workshops** in the examples viewer to find 23 desktop exercises in nine downloads. Search by app, filename or task. The checks for these exercises are separate from the original 22 project tests. Each download opens into its own folder. You can extract all 31 projects together in a fresh directory.

| Workshop | What you can do |
| --- | --- |
| [PDF to CADCraft](desktop/cadcraft) | Compare a vector drawing with a scan. Check the printed scale, two holes and eight labels. |
| [PDF to SolidCraft](desktop/solidcraft/from-pdf) | Use both editors to produce a DXF and a flat sketch. Prepare a profile and optionally make a plate. |
| [Four types of PDF](desktop/cadcraft/More%20PDFs) | Work with a second page, a rotated drawing, notes and outlined letters. |
| [Shuttle and Span](desktop/solidcraft/workshop) | Test a moving four-part assembly and review a saved drawing. |
| [Two tiles](desktop/solidcraft) | Keep two designs with the same name separate. Check Save As and try a different pair. |
| [Meridian](desktop/solidcraft/meridian) | Raise a wire sculpture. Check the saved post volume and base diameter. |
| [Cove](desktop/solidcraft/cove) | Fold a tray and match its flat DXF and bend table to the saved model. |
| [Atlas](desktop/solidcraft/atlas) | Move either of two sliders in a 100-drawer cabinet and check a 25-pose motion study. |
| [Prism](desktop/solidcraft/prism) | Turn a colour dial, measure clearance and inspect a section. Compare two power supplies and check the motor warnings. |

**Prism requires SolidCraft 0.79 on desktop.** Meridian, Cove and Atlas were checked with 0.78. Check the version in the editor first. Saving Meridian with 0.77 can drop its named measurements. The comparison pages work offline in your browser. Editing uses the desktop app.

In each of those workshops you can copy the command for a single session, then send the request. You can also copy the guide and request together. To remember a guide for later, choose it under **Manage → SolidCraft** in the matching desktop profile. The original starter stays selected until you change it.

For the two-editor example, open **From PDF to sketch → Both apps**. Copy only Shelf.pdf to an empty working directory. With the compact Linux example profile, run `qcodex --apps cad,solid` there and paste the short request. A client with the native SolidCraft menu uses [the full request](desktop/solidcraft/from-pdf/Full%20menu.txt) instead. [Check which menu you have](desktop/solidcraft/from-pdf#choose-the-desktop-menu) before starting. The [checked runs](desktop/cadcraft/checks.json) use the example PDF. Other PDFs may require tracing, text recognition and a known length on each axis.

[Download the complete offline library](QCodex-Examples.zip?raw=true) · [Read the 22 original guides](assets/guides) · [Choose a desktop guide](desktop) · [See the four SolidCraft projects](assets/studio) · [Get the desktop apps](https://cli-dl.ksu.codes/#downloads)

Extract the whole ZIP and open `Examples and Prefills/index.html`. Pick an app or a project, read its expected result and download the project. Work in a fresh folder. A **prefill** here is the public text that gives QCodex a worked example before you send a request. You can read the exact text for every project. Choose **Copy desktop text** to use the instructions the desktop launcher prepares. The version next to the example identifies the editor used for the original test. Check your editor for its current version. Where the launcher adds tips or changes the tool names, **Original public guide** lets you compare and copy the text used in that test. The guide download keeps both sets under `desktop/` and `guides/`. The paired PDF workflow uses its own text. Optional worked examples from a workshop are available to copy separately.

For an example, choose **SolidCraft → Bearing wheel**. Open a copy of Orbit.sc and increase the bearing clearance to 0.25 mm. The four solids should remain closed. The volume should decrease from 12,360.15 to 12,291.30 mm³. Compare your result with the edited model in the 3D viewer. The SolidCraft examples use 0.77. A 0.77 save can discard saved measurements from 0.78 files. Keep originals with measurements in 0.78.

## What was tested

The workshop update includes a separate index in `workshops.json`. It preserves the original records and profile IDs. The public and local viewers were exercised at widths from 320 to 1,440 CSS pixels. Four complete runs checked every request, command and workshop guide, both download controls, the contents of each ZIP and the paired opt-out. The opt-out and preference checks use the local manager. These checks cover the viewer. The app-specific pages above describe the actual editor and model runs.

The December 30, 2026 project snapshot covers 17 Craft apps plus DiaCraft. Each has a desktop starter. Four additional SolidCraft projects have editable files, repeatable build commands, comparison models and their own instructions. Most starters create a file from a request. Projects that need an input include it.

| Check | What it establishes |
| --- | --- |
| Ubuntu QCodex 0.1.0-beta.5 | The 18 starters and four additional projects passed scripted MCP checks in a linked editor and in the background. The starter runs discovered 408 tools and made 234 and 229 successful calls respectively. This covers selected workflows. |
| Live model editing | The individual SolidCraft entries distinguish model attempts from scripted checks. A saved file can pass a geometry check even when the model misses a requested step. |
| KSU guide recall | Qwen4 found the requested filename in 22 of 22 guides. All 22 follow-ups reported some reused input. DesignCraft and TextureCraft needed another attempt to rename the output correctly. This check only reads instructions. |
| Local checkpoint reuse | An isolated MiniCPM5 test restored public guide prefixes for two synthetic users, including after a worker restart. Live reuse across different KSU accounts remains unverified. |

For desktop editing, work in the installed apps. The browser column describes separate WebOS capabilities at the time of testing. The optional local manager stores choices in the browser and exports a JSON profile. Opening the library does not change a model, send prompts, modify account settings or install a checkpoint. Context budgets shown in the viewer are proposed limits.

## Rebuild and verify

Use Python 3.10 or later in this directory. These steps work offline using only the standard library.

```sh
python3 build.py
python3 build.py --manager
python3 -m unittest -v test_library
```

Publish the contents of `build/public/` together, preserving relative paths. The all-project download includes the 22 original projects and the nine desktop ZIPs. The guide download contains the 22 original guides, three SolidCraft 0.78 guides, the SolidCraft 0.79 Prism guide, desktop additions, shared PDF guide and optional worked examples. Keep `build/manager/` local. Each output contains a manifest and has an adjacent ZIP. The distributed archive has SHA-256 `e4905b734e0cd57df36783ed6a61cd4471ae0f5176ea4a62471f526f25982bdd`. A different zlib release can produce different compressed bytes.

To exercise the interface, run `python3 check_browser.py` and `python3 check_workshops.py` in a Python environment with Playwright and Chromium. Set `CHROMIUM` to an alternate browser executable if needed. The test uses isolated contexts for six viewport sizes and checks navigation, filters, exported choices and download hashes. Use `--quick` to skip the full download checks. Run `python3 check_prism.py` to extract the standalone workshop, try all four prompts, compare the six views and verify the design downloads in an offline browser at seven viewport sizes. This browser check exercises the example viewer. Use the [Prism verifier](desktop/solidcraft/prism/README.md) to check the designs with the SolidCraft CLI.

The source snapshot pairs each example with an app version, guide hash and dated results. Guide files are UTF-8 with LF line endings. Refresh the checks when changing a guide. Keep personal data, account identifiers, API keys, logs and private model state out of these public assets.
