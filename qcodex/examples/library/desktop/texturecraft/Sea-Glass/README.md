# Sea Glass

Use one material on two spheres. Change the surface finish and watch what happens to the reflection. The project files keep the original material and a separate wear setting for each layer.

| Polished · 0.22 | Frosted · 0.80 |
| --- | --- |
| ![Teal sphere with a sharp rectangular reflection](Reference/Polished.png) | ![Teal sphere with a soft matte finish](Reference/Frosted.png) |
| [Open Polished.tcraft](Reference/Polished.tcraft) | [Open Frosted.tcraft](Reference/Frosted.tcraft) |

## Start on desktop

Use a fresh session with TextureCraft and MaterialCraft installed. Open [the workshop](index.html) for a visual check. The files stay on this computer. To run the example with QCodex, open a terminal in this folder and start `qcodex-texture`. To edit the source too, start `qcodex-all --apps material,texture`.

This request uses the optional Linux comparison profile. The helper checks for a fresh session, imports the material and sets only the linked fill’s exposed grayscale input. It reopens each file, checks the material bytes and setting, shows two previews and leaves the second project active. Copy the request below. Naming the tool helps smaller models choose it.

> Call material_compare once with SeaGlass.mcraft. On a 256-pixel sphere save Polished.tcraft with the original wear and Frosted.tcraft with wear 0.80. Compare the two verified finishes. Higher wear here means a softer reflection.

Use a fresh folder or new filenames to keep earlier work. Leave the reference files in their subfolder. On a repeat run QCodex can replace a file of the same name.

## Make the pair by hand

1. In TextureCraft create a new **Sphere** project at **256 × 256**. Import `SeaGlass.mcraft` as a linked material above the initial paint layer. Leave the original material alone.
2. With the new fill selected, save the project as `Polished.tcraft` in this folder.
3. In the fill properties open **Material**. Set **Surface wear** to **0.80**. Use **Save As** to write `Frosted.tcraft`.
4. Reopen each copy and compare the two finishes. You can also load them into [the offline checker](index.html#check). It checks the original material and all pixels of the color and roughness maps.

## Check your work

1. Reopen both projects in TextureCraft. The frosted sphere has a softer highlight and the same teal color.
2. Select **SeaGlass 1** in Layers. In **Properties – Fill**, choose **Material** and inspect **Surface wear**. The polished file uses 0.22 and the frosted file uses 0.80.
3. Choose **Open in MaterialCraft** to see the source graph. Its default is still 0.22. Adjusting wear in TextureCraft changes a layer setting, so another project can keep the original finish.

## Try a second color

Start with a fresh copy of [Frosted.tcraft](Reference/Frosted.tcraft). Select its linked fill and choose **Open in MaterialCraft**. When the window appears, use `qcodex-all --apps material,texture` from the project folder to connect both editors. Confirm that SeaGlass is open in MaterialCraft before changing it.

> In the SeaGlass source graph, change only the uniform node feeding base color to #dd7a39. Keep the original source file unchanged. Export this graph as Amber.mcmat. In TextureCraft add Amber.mcmat above the teal fill, save as Amber.tcraft and reopen it. Verify the amber layer and the original teal layer are both present.

The [published material](Reference/Amber.mcmat) starts with polished wear. Hide the new layer in [the returned project](Reference/Amber.tcraft) to see the frosted teal underneath. **File → Send to TextureCraft** in the desktop editor also publishes a material to the library. Use the QCodex `material_export` tool for a named file in the project folder.

## How the example works

The [source graph](SeaGlass.mcraft) starts from the Metallic Roughness template. A uniform color of `#147f84` feeds the base color output. A separate grayscale node feeds roughness. Its exposed input is called `wear`. TextureCraft stores this grayscale input in a four-channel color, so 0.80 is sent as `[0.8, 0.8, 0.8, 1]`.

The shortcut takes two different project filenames and an opaque grayscale color parameter. It uses the current working folder. A failed comparison lists any saves it confirmed. Check any such files before trying again in a fresh session.

The [individual tool example](recipe.json) uses the same files in a visible window or headless session. Import the graph with `material_load`, check which layer was added, and use `material.link.set` on that layer. The last step captures the editor viewport when linked and renders a preview when headless. For another material, check its exposed input names and types before editing.

This exercise uses the desktop MaterialCraft tools to calculate the linked maps. The two PNG references and the local checker work in a browser without an editor or model connection.

## Which file should I open?

| File | TextureCraft 0.7.4 | MaterialCraft 0.5.1 |
| --- | --- | --- |
| `.tcraft` | Open the project. | Open its linked source from the fill properties in TextureCraft. |
| `.mcraft` | Import as a linked fill. | Open the source package. |
| `.mcmat` | Import as a linked fill. | Open the published material. |
| `.tcmat` | Import as a smart material. | Use TextureCraft for this format. |

For individual QCodex tools, `project_open` opens the TextureCraft project and `material_load` adds the other three formats to it. MaterialCraft uses `package_open` for the source and published material. The comparison tool takes a linked source or published material. It needs a clean session and both apps installed.

## Use individual tools

If the menu includes material_load and command_run, try the original request below. Both editors and their tools must be installed. The Linux QCodex 0.179.0 trial with Qwen4 saved and reopened both files using individual commands. It returned the frosted screenshot. The shorter request above returned both previews.

## What worked with the local model

On Linux the shorter request above produced two checked files and two previews with MiniCPM5 2B Q4_K_M and the 24-tool comparison profile. The original request was harder for the model.

```text
Make a 256-pixel sphere using SeaGlass.mcraft. Save the polished version as Polished.tcraft. Set Surface wear to 0.80 on the linked fill, leaving the original material alone. Save as Frosted.tcraft, reopen it and show me how the reflection changed. Keep both files next to SeaGlass.mcraft.
```

With just the starter guide and ordinary menu, the model repeatedly listed commands. With more instructions it sometimes saved both files but mixed up the settings when reporting the result. This is why the checker reads the saved projects independently. Use the shorter request for this exercise.

The comparison profile is an optional addition to the Python launcher for Linux. The files and local checker also work without that profile. The tests here cover desktop editing and offline file checks. WebOS can open the projects manually. Its public QCodex menu does not offer TextureCraft or MaterialCraft editing for this exercise.
