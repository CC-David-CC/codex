# Sea Glass · desktop checks

[Open the workshop](Sea-Glass) or [download the 15 files](Sea-Glass.zip). Use the original material on a sphere, change the surface wear and check the two saved projects. The offline page can verify your files without an account.

## Choose a request

For a desktop menu with the individual editing tools, start a new session in the extracted folder. Install both editors and their tools. Check for `material_load` and `command_run` in TextureCraft.

> Make a 256-pixel sphere using SeaGlass.mcraft. Save the polished version as Polished.tcraft. Set Surface wear to 0.80 on the linked fill, leaving the original material alone. Save as Frosted.tcraft, reopen it and show me how the reflection changed. Keep both files next to SeaGlass.mcraft.

For the [optional Linux profile](../#connect-the-desktop-material-editors), first check for `material_compare` in the menu. This tool uses a fresh session and returns both previews together.

> Call material_compare once with SeaGlass.mcraft. On a 256-pixel sphere save Polished.tcraft with the original wear and Frosted.tcraft with wear 0.80. Compare the two verified finishes. Higher wear here means a softer reflection.

The signed installer has its own tool list. If the comparison tool is absent, use the first request or follow the [manual steps](Sea-Glass/#make-the-pair-by-hand). The WebOS TextureCraft editor has no browser QCodex editing menu in this version. The offline checker runs separately in a browser.

## What the editors accepted

These checks used the native TextureCraft 0.7.4 and MaterialCraft 0.5.1 tools on Ubuntu. Each command in this table has its own file type. Opening a project and importing a material do different things.

| File | TextureCraft project.open | TextureCraft material.load | MaterialCraft package.open |
| --- | --- | --- | --- |
| Polished, Frosted or Amber `.tcraft` | Opens the project | Use project.open | Rejects |
| SeaGlass.mcraft | Rejects | Adds a linked fill | Opens |
| Amber.mcmat | Rejects | Adds a linked fill | Opens |
| Teal.tcmat | Rejects | Adds a smart material | Rejects |

The [native check](check_formats.py) creates Teal.tcmat from the Frosted project. It saved each import as a new project and compared the layers after a separate process reopened it. All 22 expected successes and seven expected rejections matched. To repeat with the two command-line programs on your path, run the following from this directory.

```sh
python3 check_formats.py "$(command -v texturecraft-cli)" "$(command -v materialcraft-cli)"
```

## What QCodex did

The [measurements](checks.json) include the tested binary hashes, exact prompts and results. QCodex 0.179.0 used the normal Qwen4 GPU model and the 24-tool TextureCraft menu. Both sessions began with just SeaGlass.mcraft. Times are single measurements on this setup.

| Trial | Result | Time |
| --- | --- | ---: |
| Original request, linked window | 11 TextureCraft calls and one resource lookup. Reopened both projects and showed the frosted viewport. | 40 s |
| Named tool, project-only session | One TextureCraft call. Reopened both projects, showed both previews and identified the two settings correctly. | 29 s |

The first linked trial reached the test runner’s ten-request limit before its final reply. Both files passed inspection. The completed linked trial above used a fresh session and a higher limit. The original request produced only one screenshot. Use the named request to see both finishes together.

For each saved pair a separate TextureCraft process read the linked setting. The source bytes stayed intact. An independent decoder and the workshop checker verified the 256 × 256 color and roughness maps. The settings were 0.22 and 0.80. The preview sent back to the model and the file checks are recorded separately.

## What the local model did

MiniCPM5 2B Q4_K_M used a local test client with the real desktop MCP server. It received text results while the user received the previews. Earlier free-form trials sometimes repeated command searches or reported the wrong finish. With the named request, one comparison call produced the right pair and two previews with the starter guide, without the guide and with examples hidden. A fourth request changed the filenames and the second wear to 0.65. Both outputs matched that request.

## What the tools did directly

The [step-by-step recipe](Sea-Glass/recipe.json) and related editing checks passed 20 calls each in a linked window, headless mode, project-only mode and the full native menu. The optional comparison helper passed four separate modes, including one with examples hidden, plus five rejection cases per mode. The full native menu keeps the individual tools. These checks exercise the editors independently of model choice.
