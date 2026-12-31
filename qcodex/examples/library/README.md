# QCodex examples and public instructions

[Convert a PDF into an editable 2D drawing](desktop/cadcraft). Compare a vector page with a traced scan, check the actual size and edit a revision label in CADCraft.

[Open the SolidCraft Workshop](desktop/solidcraft/workshop) for a moving four-part assembly and a dimensioned drawing. Both desktop exercises include editable designs, QCodex guides and a repeatable offline check.

For a separate desktop exercise, [try two unsaved SolidCraft designs with the same title](desktop/solidcraft). It includes a Linux MCP profile and six checked reference files. This exercise is separate from the 22-project catalog.

[Download the complete offline library](QCodex-Examples.zip?raw=true) · [Read the 22 guides](assets/guides) · [Choose a desktop guide](desktop) · [See the four SolidCraft projects](assets/studio) · [Get the desktop apps](https://cli-dl.ksu.codes/#downloads)

Extract the whole ZIP and open `Examples and Prefills/index.html`. Pick an app or a project, read its expected result and download the project. Work in a fresh folder. A **prefill** here is the public text that gives QCodex a worked example before you send a request. You can read the exact text for every project.

For an example, choose **SolidCraft → Bearing wheel**. Open a copy of Orbit.sc and increase the bearing clearance to 0.25 mm. The four solids should remain closed. The volume should decrease from 12,360.15 to 12,291.30 mm³. Compare your result with the edited model in the 3D viewer. The SolidCraft examples use 0.77. A 0.77 save can discard saved measurements from 0.78 files. Keep originals with measurements in 0.78.

## What was tested

This December 30, 2026 snapshot covers 17 Craft apps plus DiaCraft. Each has a desktop starter. Four additional SolidCraft projects have editable files, repeatable build commands, comparison models and their own instructions. Most starters create a file from a request. Projects that need an input include it.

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

Publish the contents of `build/public/` together, preserving relative paths. Keep `build/manager/` local. Each output contains a manifest and has an adjacent ZIP. The distributed archive has SHA-256 `4f13ecc827f8822b9a5fe62b2ed2ea5a5ca9f66a329be2641b52040d445b11fa`. A different zlib release can produce different compressed bytes.

To exercise the interface, run `python3 check_browser.py` in a Python environment with Playwright and Chromium. Set `CHROMIUM` to an alternate browser executable if needed. The test uses isolated contexts for six viewport sizes and checks navigation, filters, exported choices and download hashes. Use `--quick` to skip the full download checks.

The source snapshot pairs each example with an app version, guide hash and dated results. Guide files are UTF-8 with LF line endings. Refresh the checks when changing a guide. Keep personal data, account identifiers, API keys, logs and private model state out of these public assets.
