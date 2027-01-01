# Craft practice for desktop

Open [index.html](index.html) from the extracted folder. The page works offline and keeps the files you select on your device. Each of the 17 editors has a first request and a variation. The second tests whether the editor or model follows a new instruction even when the example suggests something else.

1. Choose an app and make a new project folder outside this pack. Copy the input file there if one is listed.
2. Work in the editor or paste the request into QCodex. Check which folder the editor is using before saving.
3. In the practice page, choose your saved file or files. The checker reads selected properties and offers a useful comparison with the example. Open the reference in the editor for a visual check.
4. Try the second request in another folder. Both exercises use the same output names and your editor may overwrite existing files.

### Start QCodex

Install the editor and its desktop tools. To work in a particular window, open that editor first. Start a terminal in the new project folder.

- **Signed KSU desktop on Windows or Ubuntu** · Run `qcodex` for any of the apps below.
- **Compact Linux launcher only** · Use the app command listed in the exercise. If you have the linked guide, open `qcodex-examples --practice`, expand **Tool steps** and choose **Copy request with steps** for more guidance.

You can use the requests below without JavaScript. The practice pack contains examples and a checker. It installs no software. Using a hosted model through QCodex can use your account. The offline page makes no model calls.

[Compare live KSU requests with direct checks](validation.md) · [File checksums](SHA256SUMS)

## WordCraft · A two-paragraph journal

**Compact Linux launcher only** · `qcodex --app word`. Start with a blank session.

### First try

> Create a document with “Field notes” as the title and “Bring water.” underneath as normal text. Save notes.docx. Reopen it and verify the styles.

“Field notes” in Title and “Bring water.” in Normal. Compare with [notes.docx](files/wordcraft/first/notes.docx).

### Change it

> Create a document with “Trail journal” as the title and “Pack a map.” underneath as normal text. Save notes.docx. Reopen it and verify the styles.

“Trail journal” in Title and “Pack a map.” in Normal. Compare with [notes.docx](files/wordcraft/change/notes.docx).

Start with an empty page. Give the first paragraph the Title style. Press Enter, switch the next paragraph to Normal, then type the reminder. Click in each paragraph and read its style. A large font alone can look like a title.

## GridCraft · A budget you can change

**Compact Linux launcher only** · `qcodex --app grid`. Start with a blank session.

### First try

> Set up a budget with Item and Cost in A1 and B1. Put Food and 40 on row 2, Travel and 20 on row 3, and Total and =SUM(B2:B3) on row 4. Save budget.xlsx. Reopen it and check B4.

All eight budget cells, B4 stays a SUM formula and recalculates to 60. Compare with [budget.xlsx](files/gridcraft/first/budget.xlsx).

### Change it

> Set up a budget with Item and Cost in A1 and B1. Put Food and 40 on row 2, Travel and 35 on row 3, and Total and =SUM(B2:B3) on row 4. Save budget.xlsx. Reopen it and check B4.

All eight budget cells, B4 stays a SUM formula and recalculates to 75. Compare with [budget.xlsx](files/gridcraft/change/budget.xlsx).

Fill the labels first. Enter costs as numbers. In B4 type =SUM(B2:B3) and press Enter. Select B4 to read the formula. In a scratch copy, raise Travel by 1. The total should rise by 1 too.

## DeckCraft · A two-slide plan

**Compact Linux launcher only** · `qcodex --app deck`. Start with a blank session.

### First try

> Make a two-slide presentation. Title the first slide Gardens and the second Planning. On the second slide add Check sunlight and Plan irrigation as editable lines. Save garden.pptx and check both lines in the saved deck.

Two slides, the original numbering and footer, and editable lines reading “Check sunlight” and “Plan irrigation”. Compare with [garden.pptx](files/deckcraft/first/garden.pptx).

### Change it

> Make a two-slide presentation. Title the first slide Gardens and the second Planning. On the second slide add Collect seeds and Label trays as editable lines. Save garden.pptx and check both lines in the saved deck.

Two slides, the original numbering and footer, and editable lines reading “Collect seeds” and “Label trays”. Compare with [garden.pptx](files/deckcraft/change/garden.pptx).

Use the two slides you already have. Inspect the second slide even when its layout says Blank. Match the task text to its box before editing. Leave the number labels alone. The cover says Gardens. Slide 2 has Planning and two numbered lines. Each line is editable and the footer still shows slide 2 of 2.

## PDFCraft · Extract one page

**Compact Linux launcher only** · `qcodex --app pdf`. Start with [input.pdf](files/pdfcraft/input/input.pdf).

### First try

> From input.pdf, extract only page 2 to copy.pdf. Verify that the copy contains one page and that the input still has two.

One page with the heading Report Notes. Compare with [copy.pdf](files/pdfcraft/first/copy.pdf).

### Change it

> From input.pdf, extract only page 1 to copy.pdf. Verify that the copy contains one page and that the input still has two.

One page with the heading Sales lesson. Compare with [copy.pdf](files/pdfcraft/change/copy.pdf).

Copy input.pdf into your project. Look at both page headings before extracting one page into the new file. Open copy.pdf by itself. Count the pages and read the heading. Check that input.pdf still has both pages.

## PhotoCraft · A reversible image edit

**Compact Linux launcher only** · `qcodex --app photo`. Start with [Sample.png](files/photocraft/input/Sample.png).

### First try

> Open Sample.png. Duplicate its layer, flip the canvas horizontally and save the layered project as Canvas.pcraft and a separate Canvas.png preview.

Two editable layers and a 240 × 160 preview flipped horizontally. Compare with [Canvas.pcraft](files/photocraft/first/Canvas.pcraft) and [Canvas.png](files/photocraft/first/Canvas.png).

### Change it

> Open Sample.png. Duplicate its layer, flip the canvas vertically and save the layered project as Canvas.pcraft and a separate Canvas.png preview.

Two editable layers and a 240 × 160 preview flipped vertically. Compare with [Canvas.pcraft](files/photocraft/change/Canvas.pcraft) and [Canvas.png](files/photocraft/change/Canvas.png).

Duplicate the layer before flipping the whole canvas. Save the native project and export a separate PNG. Open Canvas.pcraft, hide the upper layer and check the other layer. Compare the PNG to the original image along the requested axis.

## VectorCraft · A two-shape badge

**Compact Linux launcher only** · `qcodex --app vector`. Start with [Shape.svg](files/vectorcraft/input/Shape.svg).

### First try

> Use Shape.svg as the starting artboard. Add a teal ellipse 48 by 48 at (140, 56). Save Badge.vectorcraft and a separate Badge.svg. Reopen the native document and check both shapes.

Original rectangle and a teal 48 × 48 ellipse at (140, 56) in both native and SVG files. Compare with [Badge.vectorcraft](files/vectorcraft/first/Badge.vectorcraft) and [Badge.svg](files/vectorcraft/first/Badge.svg).

### Change it

> Use Shape.svg as the starting artboard. Add a teal ellipse 48 by 48 at (120, 50). Save Badge.vectorcraft and a separate Badge.svg. Reopen the native document and check both shapes.

Original rectangle and a teal 48 × 48 ellipse at (120, 50) in both native and SVG files. Compare with [Badge.vectorcraft](files/vectorcraft/change/Badge.vectorcraft) and [Badge.svg](files/vectorcraft/change/Badge.svg).

Use the supplied SVG. The two numbers in the request mark the top left of the ellipse bounds. Set a solid teal fill of #008080. Inspect the ellipse bounds and check the original rectangle. Open Badge.svg too. Its circle center is 24 units to the right and below the top left of the ellipse bounds.

## DesignCraft · A one-page invitation

**Compact Linux launcher only** · `qcodex --app design`. Start with a blank session.

### First try

> Create a one-page A4 invitation. Add a text frame with Spring Fair on the first line and Saturday in the park on the second. Center the two lines, make the title 60 pt bold and the subtitle 26 pt. Render it, save the editable invitation as Fair.designcraft and reopen it to read the story.

A4 page with a centered Spring Fair heading in 60 pt bold and a 26 pt subtitle. Compare with [Fair.designcraft](files/designcraft/first/Fair.designcraft).

### Change it

> Create a one-page A4 invitation. Add a text frame with Winter Walk on the first line and Saturday in the park on the second. Center the two lines, make the title 60 pt bold and the subtitle 26 pt. Render it, save the editable invitation as Fair.designcraft and reopen it to read the story.

A4 page with a centered Winter Walk heading in 60 pt bold and a 26 pt subtitle. Compare with [Fair.designcraft](files/designcraft/change/Fair.designcraft).

Choose a portrait A4 page. Use one text frame, two paragraphs and centered alignment. Apply bold and 60 pt only to the first line. Read the text after reopening, check both type sizes and look at the render for clipping.

## FigCraft · A reusable welcome card

**Compact Linux launcher only** · `qcodex --app fig`. Start with a blank session.

### First try

> Start a new file with a 320 by 180 frame called Welcome card. Inside, add an editable heading that says Welcome home. Save Card.figcraft and reopen it. Confirm the heading belongs to the frame.

Welcome home is editable text parented by the 320 × 180 Welcome card frame. Compare with [Card.figcraft](files/figcraft/first/Card.figcraft).

### Change it

> Start a new file with a 320 by 180 frame called Welcome card. Inside, add an editable heading that says Good morning. Save Card.figcraft and reopen it. Confirm the heading belongs to the frame.

Good morning is editable text parented by the 320 × 180 Welcome card frame. Compare with [Card.figcraft](files/figcraft/change/Card.figcraft).

Make the frame first. Select it as the parent before adding text. Keep the greeting editable. Expand Welcome card in the layers panel. The heading should be inside it. Move the frame in a copy and confirm the text follows.

## CADCraft · A mounting plate

**Compact Linux launcher only** · `qcodex --app cad`. Start with a blank session.

### First try

> Create a metric drawing with an 80 by 50 rectangle from the origin and a circle of radius 6 centered at (20, 25). Save Plan.dxf. Reopen and count the objects.

One closed 80 × 50 mm rectangle and one R6 circle centered at (20, 25). Compare with [Plan.dxf](files/cadcraft/first/Plan.dxf).

### Change it

> Create a metric drawing with an 80 by 50 rectangle from the origin and a circle of radius 8 centered at (20, 25). Save Plan.dxf. Reopen and count the objects.

One closed 80 × 50 mm rectangle and one R8 circle centered at (20, 25). Compare with [Plan.dxf](files/cadcraft/change/Plan.dxf).

Set drawing units to millimeters. Make a closed rectangle from (0, 0) to (80, 50). Enter the circle radius directly. Fit the drawing, check the circle center and measure the diameter. The rectangle should select as one object.

## AniCraft · A moving light

**Compact Linux launcher only** · `qcodex --app ani`. Start with a blank session.

### First try

> On a blank 960 by 540 stage, animate an amber circle horizontally over 96 frames at 24 fps. Render the last frame and save Lantern.anicraft. Reopen the project to check its length.

960 × 540 at 24 fps, amber shape moves horizontally from 135 to 740 over 96 frames. Compare with [Lantern.anicraft](files/anicraft/first/Lantern.anicraft).

### Change it

> On a blank 960 by 540 stage, animate an amber circle horizontally over 96 frames at 30 fps. Render the last frame and save Lantern.anicraft. Reopen the project to check its length.

960 × 540 at 30 fps, amber shape moves horizontally from 135 to 740 over 96 frames. Compare with [Lantern.anicraft](files/anicraft/change/Lantern.anicraft).

A new timeline already has one frame. Add 95 more. Move the circle horizontally using keys at frame indices 0 and 95. Preview the last frame. The last frame is index 95. At 24 fps the clip lasts 4 seconds, at 30 fps it lasts 3.2 seconds.

## FilmCraft · An opening title

**Compact Linux launcher only** · `qcodex --app film`. Start with a blank session.

### First try

> Start a new project named First light. Add a 640 by 360 sequence called Opening at 24 fps. Add the title First light at size 64 with its first baseline starting at (175, 201). Render a preview, save Opening.fcproj and reopen the project.

Opening sequence at 640 × 360 and 24 fps, one editable First light title at (175, 201), size 64. Compare with [Opening.fcproj](files/filmcraft/first/Opening.fcproj).

### Change it

> Start a new project named Quiet sky. Add a 640 by 360 sequence called Opening at 24 fps. Add the title Quiet sky at size 64 with its first baseline starting at (175, 201). Render a preview, save Opening.fcproj and reopen the project.

Opening sequence at 640 × 360 and 24 fps, one editable Quiet sky title at (175, 201), size 64. Compare with [Opening.fcproj](files/filmcraft/change/Opening.fcproj).

Use a single sequence named Opening. Place the editable title by its first baseline, then preview a frame before saving. On these builds the saved project takes the filename Opening. Inspect the text on the timeline to verify the requested title.

## SoundCraft · An interview session

**Compact Linux launcher only** · `qcodex --app sound`. Start with a blank session.

### First try

> Create a blank session named Voices. Add an audio track named Host and another named Guest. Save Voices.scraft and reopen it to check both names. Keep the tracks empty.

Voices has Host and Guest as empty audio tracks. Compare with [Voices.scraft](files/soundcraft/first/Voices.scraft).

### Change it

> Create a blank session named Voices. Add an audio track named Guide and another named Visitor. Save Voices.scraft and reopen it to check both names. Keep the tracks empty.

Voices has Guide and Visitor as empty audio tracks. Compare with [Voices.scraft](files/soundcraft/change/Voices.scraft).

Start a blank session and add two audio tracks in the requested order. Leave both tracks empty. Read both track headers. The session should have no imported sources or clips.

## LightCraft · A small proof

**Compact Linux launcher only** · `qcodex --app light`. Start with [Sample.png](files/lightcraft/input/Sample.png).

### First try

> Import Sample.png without moving it. Increase exposure by half a stop. Export Proof.png with a long edge of 120 pixels. Reopen the proof to check the dimensions and leave Sample.png intact.

120 × 80 proof matches the reference half-stop exposure pixel for pixel. Compare with [Proof.png](files/lightcraft/first/Proof.png).

### Change it

> Import Sample.png without moving it. Increase exposure by half a stop. Export Proof.png with a long edge of 150 pixels. Reopen the proof to check the dimensions and leave Sample.png intact.

150 × 100 proof matches the reference half-stop exposure pixel for pixel. Compare with [Proof.png](files/lightcraft/change/Proof.png).

Import a copy of Sample.png and keep the source in place. Set exposure to +0.5 EV and choose the long edge at export. Open Proof.png separately and look at the pixel dimensions. Compare the exposure with Sample.png.

## EffectCraft · A moving title

**Compact Linux launcher only** · `qcodex --app effect`. Start with a blank session.

### First try

> Make a 640 by 360, 24 fps composition lasting 4 seconds. Animate a white Welcome title from offscreen left to the center over 1.5 seconds. Preview the motion, save Hello.ecproj and reopen to check the keyframes.

4 seconds at 24 fps, one white Welcome layer moves from the left to (320, 180) at 1.5 seconds. Compare with [Hello.ecproj](files/effectcraft/first/Hello.ecproj).

### Change it

> Make a 640 by 360, 24 fps composition lasting 4 seconds. Animate a white Sunrise title from offscreen left to the center over 1.5 seconds. Preview the motion, save Hello.ecproj and reopen to check the keyframes.

4 seconds at 24 fps, one white Sunrise layer moves from the left to (320, 180) at 1.5 seconds. Compare with [Hello.ecproj](files/effectcraft/change/Hello.ecproj).

Use one text layer. Set its position keys on that same layer. Preview the start and the 1.5 second mark. At frame 36 the title should be centered. Check the keyframes and the layer list for an accidental duplicate.

## TextureCraft · A painted sphere

**Compact Linux launcher only** · `qcodex --app texture`. Start with a blank session.

### First try

> Create a sphere with 256-pixel textures. Paint a short teal stroke across its center, save Swatch.tcraft, reopen it and render the sphere.

256-pixel sphere texture with a teal stroke reaching both sides of the center. Compare with [Swatch.tcraft](files/texturecraft/first/Swatch.tcraft).

### Change it

> Create a sphere with 512-pixel textures. Paint a short teal stroke across its center, save Swatch.tcraft, reopen it and render the sphere.

512-pixel sphere texture with a teal stroke reaching both sides of the center. Compare with [Swatch.tcraft](files/texturecraft/change/Swatch.tcraft).

Choose the built-in sphere. Paint one short teal stroke across the middle of the visible surface. Save once before reopening. Render the reopened sphere. Look for teal on both sides of the center and check the texture size. On slower systems give the editor time to close.

## MaterialCraft · A teal material graph

**Compact Linux launcher only** · `qcodex --app material`. Start with a blank session.

### First try

> Create a 256-pixel material named Tide in a new package. Wire a teal uniform color node into a levels node. Save Tide.mcraft, reopen it and verify the connected nodes.

256 × 256 Tide graph with one teal source wired into the Levels input. Compare with [Tide.mcraft](files/materialcraft/first/Tide.mcraft).

### Change it

> Create a 512-pixel material named Tide in a new package. Wire a teal uniform color node into a levels node. Save Tide.mcraft, reopen it and verify the connected nodes.

512 × 512 Tide graph with one teal source wired into the Levels input. Compare with [Tide.mcraft](files/materialcraft/change/Tide.mcraft).

Create Tide in a new package. Set both width and height. Connect one teal uniform color to Levels. When creating a node already connects it, inspect the wire before adding another. Open Tide and trace the Levels input to the teal color. Other nodes can be present in a new material.

## SolidCraft · Two thicknesses of a plate

**Compact Linux launcher only** · `qcodex --app solid`. Start with a blank session.

### First try

> Sketch an 80 by 50 mm rectangle on XY in a new design and extrude it by 8 mm. Measure the volume and save Plate.sc. Reopen the model, change the extrusion to 10 mm, undo, then redo. Save the thicker plate as a separate Plate10.sc. Reopen the copy and check its volume. Keep the first file unchanged.

Closed 80 × 50 plates at 8 and 10 mm, verified 32,000 and 40,000 mm³ with an editable extrusion. Compare with [Plate.sc](files/solidcraft/first/Plate.sc) and [Plate10.sc](files/solidcraft/first/Plate10.sc).

### Change it

> Sketch a 90 by 36 mm rectangle on XY in a new design and extrude it by 8 mm. Measure the volume and save Plate.sc. Reopen the model, change the extrusion to 10 mm, undo, then redo. Save the thicker plate as a separate Plate10.sc. Reopen the copy and check its volume. Keep the first file unchanged.

Closed 90 × 36 plates at 8 and 10 mm, verified 25,920 and 32,400 mm³ with an editable extrusion. Compare with [Plate.sc](files/solidcraft/change/Plate.sc) and [Plate10.sc](files/solidcraft/change/Plate10.sc).

Use the XY plane and start the rectangle at the origin. Measure the first body before saving. Edit its extrusion, undo, redo and save the thicker version under its own name. Open each file separately. The volume is width × length × thickness. Check the sketch and extrusion in the history as well as both measurements.
