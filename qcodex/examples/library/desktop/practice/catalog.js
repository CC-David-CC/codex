// Synthetic desktop exercises. Paths are relative to index.html.
"use strict";
const craftExercises = [
  {
    "id": "wordcraft",
    "name": "WordCraft",
    "title": "A two-paragraph journal",
    "version": "0.22.0",
    "commit": "639c30683dd0d7d21bda80a54824888b89b7e102",
    "inputs": [],
    "first": {
      "prompt": "Create a document with “Field notes” as the title and “Bring water.” underneath as normal text. Save notes.docx. Reopen it and verify the styles.",
      "files": [
        {
          "name": "notes.docx",
          "path": "files/wordcraft/first/notes.docx",
          "bytes": 6969,
          "sha256": "0102fb20a6a0d8af508b7bcad5af8ad9a41f2a81bda12c1382810d51546d2712"
        }
      ],
      "checked": "“Field notes” in Title and “Bring water.” in Normal",
      "run": {
        "linkedCalls": 6,
        "freshCalls": 2,
        "closedInTime": true
      }
    },
    "change": {
      "prompt": "Create a document with “Trail journal” as the title and “Pack a map.” underneath as normal text. Save notes.docx. Reopen it and verify the styles.",
      "files": [
        {
          "name": "notes.docx",
          "path": "files/wordcraft/change/notes.docx",
          "bytes": 6969,
          "sha256": "4eca1d0b4d4ba78f31fe94fb305da0d2f658df864b884771c44716c8df55a3a3"
        }
      ],
      "checked": "“Trail journal” in Title and “Pack a map.” in Normal",
      "run": {
        "linkedCalls": 6,
        "freshCalls": 2,
        "closedInTime": true
      }
    },
    "difference": "Change the title and the packing reminder.",
    "tip": "Start with an empty page. Give the first paragraph the Title style. Press Enter, switch the next paragraph to Normal, then type the reminder.",
    "inspect": "Click in each paragraph and read its style. A large font alone can look like a title."
  },
  {
    "id": "gridcraft",
    "name": "GridCraft",
    "title": "A budget you can change",
    "version": "0.20.0",
    "commit": "f74686e1478261ea2a009701c3cf246651972237",
    "inputs": [],
    "first": {
      "prompt": "Set up a budget with Item and Cost in A1 and B1. Put Food and 40 on row 2, Travel and 20 on row 3, and Total and =SUM(B2:B3) on row 4. Save budget.xlsx. Reopen it and check B4.",
      "files": [
        {
          "name": "budget.xlsx",
          "path": "files/gridcraft/first/budget.xlsx",
          "bytes": 4119,
          "sha256": "8c5ecb99097d89ec0939725f1c99574ec923c7d06f0205b7942ce03c7f60bcec"
        }
      ],
      "checked": "All eight budget cells, B4 stays a SUM formula and recalculates to 60",
      "run": {
        "linkedCalls": 7,
        "freshCalls": 2,
        "closedInTime": true
      }
    },
    "change": {
      "prompt": "Set up a budget with Item and Cost in A1 and B1. Put Food and 40 on row 2, Travel and 35 on row 3, and Total and =SUM(B2:B3) on row 4. Save budget.xlsx. Reopen it and check B4.",
      "files": [
        {
          "name": "budget.xlsx",
          "path": "files/gridcraft/change/budget.xlsx",
          "bytes": 4119,
          "sha256": "b5cc7f2e11b9c5ffa085218775c6556dc2db0c0961e70c3f9cc468ace66a82f3"
        }
      ],
      "checked": "All eight budget cells, B4 stays a SUM formula and recalculates to 75",
      "run": {
        "linkedCalls": 7,
        "freshCalls": 2,
        "closedInTime": true
      }
    },
    "difference": "Travel costs 35 this time.",
    "tip": "Fill the labels first. Enter costs as numbers. In B4 type =SUM(B2:B3) and press Enter.",
    "inspect": "Select B4 to read the formula. In a scratch copy, raise Travel by 1. The total should rise by 1 too."
  },
  {
    "id": "deckcraft",
    "name": "DeckCraft",
    "title": "A two-slide plan",
    "version": "0.20.0",
    "commit": "435d00313e37b82e81aa909c3c342575abd94f27",
    "inputs": [],
    "first": {
      "prompt": "Make a two-slide presentation. Title the first slide Gardens and the second Planning. On the second slide add Check sunlight and Plan irrigation as editable lines. Save garden.pptx and check both lines in the saved deck.",
      "files": [
        {
          "name": "garden.pptx",
          "path": "files/deckcraft/first/garden.pptx",
          "bytes": 23361,
          "sha256": "b7d776ee5a360448a971734386a653da7c9b4d6196defc901e97d8e624759610"
        }
      ],
      "checked": "Two slides, the original numbering and footer, and editable lines reading “Check sunlight” and “Plan irrigation”",
      "run": {
        "linkedCalls": 11,
        "freshCalls": 3,
        "closedInTime": true
      }
    },
    "change": {
      "prompt": "Make a two-slide presentation. Title the first slide Gardens and the second Planning. On the second slide add Collect seeds and Label trays as editable lines. Save garden.pptx and check both lines in the saved deck.",
      "files": [
        {
          "name": "garden.pptx",
          "path": "files/deckcraft/change/garden.pptx",
          "bytes": 23355,
          "sha256": "ce4b4714d916db092e33c94aa6f26f596af91f7f0d3c59863c2ec34acba02aa9"
        }
      ],
      "checked": "Two slides, the original numbering and footer, and editable lines reading “Collect seeds” and “Label trays”",
      "run": {
        "linkedCalls": 7,
        "freshCalls": 3,
        "closedInTime": true
      }
    },
    "difference": "Keep both headings and replace the two planning tasks.",
    "tip": "Use the two slides you already have. Inspect the second slide even when its layout says Blank. Match the task text to its box before editing. Leave the number labels alone.",
    "inspect": "The cover says Gardens. Slide 2 has Planning and two numbered lines. Each line is editable and the footer still shows slide 2 of 2."
  },
  {
    "id": "pdfcraft",
    "name": "PDFCraft",
    "title": "Extract one page",
    "version": "0.24.0",
    "commit": "8cdd52d4c26a365fa3787855a4b2c6c9c3051784",
    "inputs": [
      {
        "name": "input.pdf",
        "path": "files/pdfcraft/input/input.pdf",
        "bytes": 1153,
        "sha256": "ddac21478008fc07e7f0e068232a77bb1255c38d0e23afe898e8f67d57e4a510"
      }
    ],
    "first": {
      "prompt": "From input.pdf, extract only page 2 to copy.pdf. Verify that the copy contains one page and that the input still has two.",
      "files": [
        {
          "name": "copy.pdf",
          "path": "files/pdfcraft/first/copy.pdf",
          "bytes": 857,
          "sha256": "eb4cd82a4709c9d740b0efa9be34a89bda091e9163b2c3f528aef779e4403b95"
        }
      ],
      "checked": "One page with the heading Report Notes",
      "run": {
        "linkedCalls": 8,
        "freshCalls": 3,
        "closedInTime": true
      }
    },
    "change": {
      "prompt": "From input.pdf, extract only page 1 to copy.pdf. Verify that the copy contains one page and that the input still has two.",
      "files": [
        {
          "name": "copy.pdf",
          "path": "files/pdfcraft/change/copy.pdf",
          "bytes": 856,
          "sha256": "5bfd6c25eed057ce7f75827493d8c330a0dce806e42e6df9a2cf3d132419970c"
        }
      ],
      "checked": "One page with the heading Sales lesson",
      "run": {
        "linkedCalls": 5,
        "freshCalls": 3,
        "closedInTime": true
      }
    },
    "difference": "Take the first page instead of the second.",
    "tip": "Copy input.pdf into your project. Look at both page headings before extracting one page into the new file.",
    "inspect": "Open copy.pdf by itself. Count the pages and read the heading. Check that input.pdf still has both pages."
  },
  {
    "id": "photocraft",
    "name": "PhotoCraft",
    "title": "A reversible image edit",
    "version": "0.26.0",
    "commit": "717f392bcf17f61ceac171827e96f09d9ff9115d",
    "inputs": [
      {
        "name": "Sample.png",
        "path": "files/photocraft/input/Sample.png",
        "bytes": 520,
        "sha256": "b399ee64b6c6fff789010397b614e0eeed0ab7d46d99ad0850361432ced6a306"
      }
    ],
    "first": {
      "prompt": "Open Sample.png. Duplicate its layer, flip the canvas horizontally and save the layered project as Canvas.pcraft and a separate Canvas.png preview.",
      "files": [
        {
          "name": "Canvas.pcraft",
          "path": "files/photocraft/first/Canvas.pcraft",
          "bytes": 11134,
          "sha256": "c60fcc1da969893e52a0cacd8894bd0e720f466035e4a5807179fe76aa268c7c"
        },
        {
          "name": "Canvas.png",
          "path": "files/photocraft/first/Canvas.png",
          "bytes": 969,
          "sha256": "675a4c83aac9ff2ae1875172c296916e659f0ffebdefee1878ef281e24c19c61"
        }
      ],
      "checked": "Two editable layers and a 240 × 160 preview flipped horizontally",
      "run": {
        "linkedCalls": 8,
        "freshCalls": 4,
        "closedInTime": true
      }
    },
    "change": {
      "prompt": "Open Sample.png. Duplicate its layer, flip the canvas vertically and save the layered project as Canvas.pcraft and a separate Canvas.png preview.",
      "files": [
        {
          "name": "Canvas.pcraft",
          "path": "files/photocraft/change/Canvas.pcraft",
          "bytes": 11129,
          "sha256": "1f5dbdf6574ee39aca8ad192aaa30d8721261a3b37d31ca9a6361263eb42c218"
        },
        {
          "name": "Canvas.png",
          "path": "files/photocraft/change/Canvas.png",
          "bytes": 968,
          "sha256": "2bd4eea465eef9d83e25b9d281f6f2b31aaa6ddb8a9104b001dc783639f180d3"
        }
      ],
      "checked": "Two editable layers and a 240 × 160 preview flipped vertically",
      "run": {
        "linkedCalls": 8,
        "freshCalls": 4,
        "closedInTime": true
      }
    },
    "difference": "Switch the flip from left–right to top–bottom.",
    "tip": "Duplicate the layer before flipping the whole canvas. Save the native project and export a separate PNG.",
    "inspect": "Open Canvas.pcraft, hide the upper layer and check the other layer. Compare the PNG to the original image along the requested axis."
  },
  {
    "id": "vectorcraft",
    "name": "VectorCraft",
    "title": "A two-shape badge",
    "version": "0.25.3",
    "commit": "be0def526d5054e8deefdd03d82514248c684bc9",
    "inputs": [
      {
        "name": "Shape.svg",
        "path": "files/vectorcraft/input/Shape.svg",
        "bytes": 152,
        "sha256": "7d8b4987606793820e73e3c2d16ad53a504e9bf4f36c606f927a6b75ae286fc8"
      }
    ],
    "first": {
      "prompt": "Use Shape.svg as the starting artboard. Add a teal ellipse 48 by 48 at (140, 56). Save Badge.vectorcraft and a separate Badge.svg. Reopen the native document and check both shapes.",
      "files": [
        {
          "name": "Badge.vectorcraft",
          "path": "files/vectorcraft/first/Badge.vectorcraft",
          "bytes": 58979,
          "sha256": "204eaf3fa84cf592e777f11010301adb19dacf4e632d151e995dbcb474ae48b2"
        },
        {
          "name": "Badge.svg",
          "path": "files/vectorcraft/first/Badge.svg",
          "bytes": 407,
          "sha256": "0c1c5a7b16a03e1cd171ff07b1b69b4de457fd0ba299a4a6af0c430a4028ac07"
        }
      ],
      "checked": "Original rectangle and a teal 48 × 48 ellipse at (140, 56) in both native and SVG files",
      "run": {
        "linkedCalls": 8,
        "freshCalls": 4,
        "closedInTime": true
      }
    },
    "change": {
      "prompt": "Use Shape.svg as the starting artboard. Add a teal ellipse 48 by 48 at (120, 50). Save Badge.vectorcraft and a separate Badge.svg. Reopen the native document and check both shapes.",
      "files": [
        {
          "name": "Badge.vectorcraft",
          "path": "files/vectorcraft/change/Badge.vectorcraft",
          "bytes": 58918,
          "sha256": "4e7c1261bdd0812c8667cde9a57eb001b491f6390b442a36a614ed444fd1b5fd"
        },
        {
          "name": "Badge.svg",
          "path": "files/vectorcraft/change/Badge.svg",
          "bytes": 407,
          "sha256": "67147c56b0aa74ca9f5c3a489ba89465a2c005dbf1bb95d87f270cf9b3938676"
        }
      ],
      "checked": "Original rectangle and a teal 48 × 48 ellipse at (120, 50) in both native and SVG files",
      "run": {
        "linkedCalls": 8,
        "freshCalls": 4,
        "closedInTime": true
      }
    },
    "difference": "Move the ellipse and keep its size.",
    "tip": "Use the supplied SVG. The two numbers in the request mark the top left of the ellipse bounds. Set a solid teal fill of #008080.",
    "inspect": "Inspect the ellipse bounds and check the original rectangle. Open Badge.svg too. Its circle center is 24 units to the right and below the top left of the ellipse bounds."
  },
  {
    "id": "designcraft",
    "name": "DesignCraft",
    "title": "A one-page invitation",
    "version": "0.23.0",
    "commit": "48f3a52d5836e091d78f9c21758abf1ce80869eb",
    "inputs": [],
    "first": {
      "prompt": "Create a one-page A4 invitation. Add a text frame with Spring Fair on the first line and Saturday in the park on the second. Center the two lines, make the title 60 pt bold and the subtitle 26 pt. Render it, save the editable invitation as Fair.designcraft and reopen it to read the story.",
      "files": [
        {
          "name": "Fair.designcraft",
          "path": "files/designcraft/first/Fair.designcraft",
          "bytes": 8895,
          "sha256": "8d7ce4b518009198ba513607b290837775914d00af4a2537fd3a0a498ff57b58"
        }
      ],
      "checked": "A4 page with a centered Spring Fair heading in 60 pt bold and a 26 pt subtitle",
      "run": {
        "linkedCalls": 14,
        "freshCalls": 3,
        "closedInTime": true
      }
    },
    "change": {
      "prompt": "Create a one-page A4 invitation. Add a text frame with Winter Walk on the first line and Saturday in the park on the second. Center the two lines, make the title 60 pt bold and the subtitle 26 pt. Render it, save the editable invitation as Fair.designcraft and reopen it to read the story.",
      "files": [
        {
          "name": "Fair.designcraft",
          "path": "files/designcraft/change/Fair.designcraft",
          "bytes": 9006,
          "sha256": "b57794c4e1b2dd08d2616f2e27a62f6825c23fc339ca55b3a7c6d3a3fb9fb5b2"
        }
      ],
      "checked": "A4 page with a centered Winter Walk heading in 60 pt bold and a 26 pt subtitle",
      "run": {
        "linkedCalls": 14,
        "freshCalls": 3,
        "closedInTime": true
      }
    },
    "difference": "Keep the layout and replace the event name.",
    "tip": "Choose a portrait A4 page. Use one text frame, two paragraphs and centered alignment. Apply bold and 60 pt only to the first line.",
    "inspect": "Read the text after reopening, check both type sizes and look at the render for clipping."
  },
  {
    "id": "figcraft",
    "name": "FigCraft",
    "title": "A reusable welcome card",
    "version": "0.21.0",
    "commit": "22fff2e46e6324b75f96dcf1af9b31cf6f2bb84d",
    "inputs": [],
    "first": {
      "prompt": "Start a new file with a 320 by 180 frame called Welcome card. Inside, add an editable heading that says Welcome home. Save Card.figcraft and reopen it. Confirm the heading belongs to the frame.",
      "files": [
        {
          "name": "Card.figcraft",
          "path": "files/figcraft/first/Card.figcraft",
          "bytes": 3272,
          "sha256": "789b66fdeca6450782f56d71e6459e15da93f433085c32acd7f5c3225de5094f"
        }
      ],
      "checked": "Welcome home is editable text parented by the 320 × 180 Welcome card frame",
      "run": {
        "linkedCalls": 11,
        "freshCalls": 2,
        "closedInTime": true
      }
    },
    "change": {
      "prompt": "Start a new file with a 320 by 180 frame called Welcome card. Inside, add an editable heading that says Good morning. Save Card.figcraft and reopen it. Confirm the heading belongs to the frame.",
      "files": [
        {
          "name": "Card.figcraft",
          "path": "files/figcraft/change/Card.figcraft",
          "bytes": 3201,
          "sha256": "05fe5928d9af34228f5efda9a76c417e5dcb8de6420f512359ff55612b9e351f"
        }
      ],
      "checked": "Good morning is editable text parented by the 320 × 180 Welcome card frame",
      "run": {
        "linkedCalls": 8,
        "freshCalls": 2,
        "closedInTime": true
      }
    },
    "difference": "Change only the greeting inside the frame.",
    "tip": "Make the frame first. Select it as the parent before adding text. Keep the greeting editable.",
    "inspect": "Expand Welcome card in the layers panel. The heading should be inside it. Move the frame in a copy and confirm the text follows."
  },
  {
    "id": "cadcraft",
    "name": "CADCraft",
    "title": "A mounting plate",
    "version": "0.22.1",
    "commit": "e9ea6fa9ae80eaadf6db6933e1dc5c299e4678d3",
    "inputs": [],
    "first": {
      "prompt": "Create a metric drawing with an 80 by 50 rectangle from the origin and a circle of radius 6 centered at (20, 25). Save Plan.dxf. Reopen and count the objects.",
      "files": [
        {
          "name": "Plan.dxf",
          "path": "files/cadcraft/first/Plan.dxf",
          "bytes": 16984,
          "sha256": "ace4d5cf308530e39e7bb437b3c8014df4e5fbe3b95262b8846e247073d021a0"
        }
      ],
      "checked": "One closed 80 × 50 mm rectangle and one R6 circle centered at (20, 25)",
      "run": {
        "linkedCalls": 12,
        "freshCalls": 2,
        "closedInTime": true
      }
    },
    "change": {
      "prompt": "Create a metric drawing with an 80 by 50 rectangle from the origin and a circle of radius 8 centered at (20, 25). Save Plan.dxf. Reopen and count the objects.",
      "files": [
        {
          "name": "Plan.dxf",
          "path": "files/cadcraft/change/Plan.dxf",
          "bytes": 16984,
          "sha256": "410e6019a2d16eaa1715fce9c0422fad09e4c59c4728708d1f517c2c9825b472"
        }
      ],
      "checked": "One closed 80 × 50 mm rectangle and one R8 circle centered at (20, 25)",
      "run": {
        "linkedCalls": 8,
        "freshCalls": 2,
        "closedInTime": true
      }
    },
    "difference": "Increase the radius from 6 to 8 mm.",
    "tip": "Set drawing units to millimeters. Make a closed rectangle from (0, 0) to (80, 50). Enter the circle radius directly.",
    "inspect": "Fit the drawing, check the circle center and measure the diameter. The rectangle should select as one object."
  },
  {
    "id": "anicraft",
    "name": "AniCraft",
    "title": "A moving light",
    "version": "0.4.0",
    "commit": "48e80262c6641916b8dbff2eed15af87e44d56a3",
    "inputs": [],
    "first": {
      "prompt": "On a blank 960 by 540 stage, animate an amber circle horizontally over 96 frames at 24 fps. Render the last frame and save Lantern.anicraft. Reopen the project to check its length.",
      "files": [
        {
          "name": "Lantern.anicraft",
          "path": "files/anicraft/first/Lantern.anicraft",
          "bytes": 3744,
          "sha256": "618b7fbc882dfe5f0d9be622eb43d10bbd538730c84c12426144c82ff3a95998"
        }
      ],
      "checked": "960 × 540 at 24 fps, amber shape moves horizontally from 135 to 740 over 96 frames",
      "run": {
        "linkedCalls": 8,
        "freshCalls": 2,
        "closedInTime": true
      }
    },
    "change": {
      "prompt": "On a blank 960 by 540 stage, animate an amber circle horizontally over 96 frames at 30 fps. Render the last frame and save Lantern.anicraft. Reopen the project to check its length.",
      "files": [
        {
          "name": "Lantern.anicraft",
          "path": "files/anicraft/change/Lantern.anicraft",
          "bytes": 3744,
          "sha256": "95293bb94cf15dc8a897998639da9f9c001ddb33e411666f1cf957e701c30564"
        }
      ],
      "checked": "960 × 540 at 30 fps, amber shape moves horizontally from 135 to 740 over 96 frames",
      "run": {
        "linkedCalls": 8,
        "freshCalls": 2,
        "closedInTime": true
      }
    },
    "difference": "Keep 96 frames and change the playback rate.",
    "tip": "A new timeline already has one frame. Add 95 more. Move the circle horizontally using keys at frame indices 0 and 95.",
    "inspect": "Preview the last frame. The last frame is index 95. At 24 fps the clip lasts 4 seconds, at 30 fps it lasts 3.2 seconds."
  },
  {
    "id": "filmcraft",
    "name": "FilmCraft",
    "title": "An opening title",
    "version": "0.21.1",
    "commit": "540a6a9f4126be6fd06a194342e3452a61b2ab4a",
    "inputs": [],
    "first": {
      "prompt": "Start a new project named First light. Add a 640 by 360 sequence called Opening at 24 fps. Add the title First light at size 64 with its first baseline starting at (175, 201). Render a preview, save Opening.fcproj and reopen the project.",
      "files": [
        {
          "name": "Opening.fcproj",
          "path": "files/filmcraft/first/Opening.fcproj",
          "bytes": 5417,
          "sha256": "46f7afa182948f4b140b3d4d13b6d41db44304e43811abada072f9087a298df6"
        }
      ],
      "checked": "Opening sequence at 640 × 360 and 24 fps, one editable First light title at (175, 201), size 64",
      "run": {
        "linkedCalls": 9,
        "freshCalls": 3,
        "closedInTime": true
      }
    },
    "change": {
      "prompt": "Start a new project named Quiet sky. Add a 640 by 360 sequence called Opening at 24 fps. Add the title Quiet sky at size 64 with its first baseline starting at (175, 201). Render a preview, save Opening.fcproj and reopen the project.",
      "files": [
        {
          "name": "Opening.fcproj",
          "path": "files/filmcraft/change/Opening.fcproj",
          "bytes": 5413,
          "sha256": "615ac02d853438cf7398b0895bef7f70250b9cd33f1bb643b43feb2dd65023b0"
        }
      ],
      "checked": "Opening sequence at 640 × 360 and 24 fps, one editable Quiet sky title at (175, 201), size 64",
      "run": {
        "linkedCalls": 9,
        "freshCalls": 3,
        "closedInTime": true
      }
    },
    "difference": "Change both the initial project name and the on-screen title.",
    "tip": "Use a single sequence named Opening. Place the editable title by its first baseline, then preview a frame before saving.",
    "inspect": "On these builds the saved project takes the filename Opening. Inspect the text on the timeline to verify the requested title."
  },
  {
    "id": "soundcraft",
    "name": "SoundCraft",
    "title": "An interview session",
    "version": "0.21.0",
    "commit": "429490ceb3cc8ba02abdbe331b0b5f0d057c043d",
    "inputs": [],
    "first": {
      "prompt": "Create a blank session named Voices. Add an audio track named Host and another named Guest. Save Voices.scraft and reopen it to check both names. Keep the tracks empty.",
      "files": [
        {
          "name": "Voices.scraft",
          "path": "files/soundcraft/first/Voices.scraft",
          "bytes": 5373,
          "sha256": "ac27270ba4d3600ae66bf2308d682755b999f88fa34a7dd529084b1d3dbcd56c"
        }
      ],
      "checked": "Voices has Host and Guest as empty audio tracks",
      "run": {
        "linkedCalls": 8,
        "freshCalls": 2,
        "closedInTime": true
      }
    },
    "change": {
      "prompt": "Create a blank session named Voices. Add an audio track named Guide and another named Visitor. Save Voices.scraft and reopen it to check both names. Keep the tracks empty.",
      "files": [
        {
          "name": "Voices.scraft",
          "path": "files/soundcraft/change/Voices.scraft",
          "bytes": 5379,
          "sha256": "a69da616419e7246bf1635257880c955c5c16a1003cdd39afeff84ca790c60af"
        }
      ],
      "checked": "Voices has Guide and Visitor as empty audio tracks",
      "run": {
        "linkedCalls": 8,
        "freshCalls": 2,
        "closedInTime": true
      }
    },
    "difference": "Rename both speakers and keep their order.",
    "tip": "Start a blank session and add two audio tracks in the requested order. Leave both tracks empty.",
    "inspect": "Read both track headers. The session should have no imported sources or clips."
  },
  {
    "id": "lightcraft",
    "name": "LightCraft",
    "title": "A small proof",
    "version": "0.24.0",
    "commit": "0c514d28e5102d7504ea1cf3a42ea37af59faa40",
    "inputs": [
      {
        "name": "Sample.png",
        "path": "files/lightcraft/input/Sample.png",
        "bytes": 520,
        "sha256": "b399ee64b6c6fff789010397b614e0eeed0ab7d46d99ad0850361432ced6a306"
      }
    ],
    "first": {
      "prompt": "Import Sample.png without moving it. Increase exposure by half a stop. Export Proof.png with a long edge of 120 pixels. Reopen the proof to check the dimensions and leave Sample.png intact.",
      "files": [
        {
          "name": "Proof.png",
          "path": "files/lightcraft/first/Proof.png",
          "bytes": 3343,
          "sha256": "7525f8700c7368f85323cbf373b31456b7f5b27711156d5de65498eb31ac840f"
        }
      ],
      "checked": "120 × 80 proof matches the reference half-stop exposure pixel for pixel",
      "run": {
        "linkedCalls": 11,
        "freshCalls": 2,
        "closedInTime": true
      }
    },
    "change": {
      "prompt": "Import Sample.png without moving it. Increase exposure by half a stop. Export Proof.png with a long edge of 150 pixels. Reopen the proof to check the dimensions and leave Sample.png intact.",
      "files": [
        {
          "name": "Proof.png",
          "path": "files/lightcraft/change/Proof.png",
          "bytes": 4161,
          "sha256": "dd45c8ade5935b2fd6613d2a31e1aad8d9c2489d09c8d4b507bf6a8c91959dfb"
        }
      ],
      "checked": "150 × 100 proof matches the reference half-stop exposure pixel for pixel",
      "run": {
        "linkedCalls": 8,
        "freshCalls": 2,
        "closedInTime": true
      }
    },
    "difference": "Raise the export size while keeping the same exposure.",
    "tip": "Import a copy of Sample.png and keep the source in place. Set exposure to +0.5 EV and choose the long edge at export.",
    "inspect": "Open Proof.png separately and look at the pixel dimensions. Compare the exposure with Sample.png."
  },
  {
    "id": "effectcraft",
    "name": "EffectCraft",
    "title": "A moving title",
    "version": "0.27.1",
    "commit": "ec63c4872f4a87db9317e7d30cccbdf95c37898f",
    "inputs": [],
    "first": {
      "prompt": "Make a 640 by 360, 24 fps composition lasting 4 seconds. Animate a white Welcome title from offscreen left to the center over 1.5 seconds. Preview the motion, save Hello.ecproj and reopen to check the keyframes.",
      "files": [
        {
          "name": "Hello.ecproj",
          "path": "files/effectcraft/first/Hello.ecproj",
          "bytes": 36786,
          "sha256": "eb8380c3a39de656abce31debf69ddbd3ea473a1488c3b72199817d2a3d2ef38"
        }
      ],
      "checked": "4 seconds at 24 fps, one white Welcome layer moves from the left to (320, 180) at 1.5 seconds",
      "run": {
        "linkedCalls": 14,
        "freshCalls": 3,
        "closedInTime": true
      }
    },
    "change": {
      "prompt": "Make a 640 by 360, 24 fps composition lasting 4 seconds. Animate a white Sunrise title from offscreen left to the center over 1.5 seconds. Preview the motion, save Hello.ecproj and reopen to check the keyframes.",
      "files": [
        {
          "name": "Hello.ecproj",
          "path": "files/effectcraft/change/Hello.ecproj",
          "bytes": 36786,
          "sha256": "46c852534b9cb6784f288325151bc13904c00b7d30c8f2b69a8a79af714711ef"
        }
      ],
      "checked": "4 seconds at 24 fps, one white Sunrise layer moves from the left to (320, 180) at 1.5 seconds",
      "run": {
        "linkedCalls": 10,
        "freshCalls": 3,
        "closedInTime": true
      }
    },
    "difference": "Replace the title while keeping the same motion.",
    "tip": "Use one text layer. Set its position keys on that same layer. Preview the start and the 1.5 second mark.",
    "inspect": "At frame 36 the title should be centered. Check the keyframes and the layer list for an accidental duplicate."
  },
  {
    "id": "texturecraft",
    "name": "TextureCraft",
    "title": "A painted sphere",
    "version": "0.7.4",
    "commit": "97f7837e997f6feba60ece0ba46768cf3c2c26ce",
    "inputs": [],
    "first": {
      "prompt": "Create a sphere with 256-pixel textures. Paint a short teal stroke across its center, save Swatch.tcraft, reopen it and render the sphere.",
      "files": [
        {
          "name": "Swatch.tcraft",
          "path": "files/texturecraft/first/Swatch.tcraft",
          "bytes": 20626,
          "sha256": "b8c7c724b6dd9972d49591213480498fac4fefe0050756dbbfb2b55b957a5a7c"
        }
      ],
      "checked": "256-pixel sphere texture with a teal stroke reaching both sides of the center",
      "run": {
        "linkedCalls": 8,
        "freshCalls": 3,
        "closedInTime": true
      }
    },
    "change": {
      "prompt": "Create a sphere with 512-pixel textures. Paint a short teal stroke across its center, save Swatch.tcraft, reopen it and render the sphere.",
      "files": [
        {
          "name": "Swatch.tcraft",
          "path": "files/texturecraft/change/Swatch.tcraft",
          "bytes": 64703,
          "sha256": "1b8b8b7148fab8bfcc13ff148649e655c50f96c4b3ec90bfdac37afa0dd8a3e8"
        }
      ],
      "checked": "512-pixel sphere texture with a teal stroke reaching both sides of the center",
      "run": {
        "linkedCalls": 7,
        "freshCalls": 3,
        "closedInTime": false,
        "repeatCloseSeconds": 11.18
      }
    },
    "difference": "Double the texture resolution.",
    "tip": "Choose the built-in sphere. Paint one short teal stroke across the middle of the visible surface. Save once before reopening.",
    "inspect": "Render the reopened sphere. Look for teal on both sides of the center and check the texture size. On slower systems give the editor time to close."
  },
  {
    "id": "materialcraft",
    "name": "MaterialCraft",
    "title": "A teal material graph",
    "version": "0.5.1",
    "commit": "bcf8182fae5a559988a0200266587e8c8e69207c",
    "inputs": [],
    "first": {
      "prompt": "Create a 256-pixel material named Tide in a new package. Wire a teal uniform color node into a levels node. Save Tide.mcraft, reopen it and verify the connected nodes.",
      "files": [
        {
          "name": "Tide.mcraft",
          "path": "files/materialcraft/first/Tide.mcraft",
          "bytes": 1523,
          "sha256": "b8e4b69c51d2ed989a2402d6dec270636bf369a7db547d016db35811e623c389"
        }
      ],
      "checked": "256 × 256 Tide graph with one teal source wired into the Levels input",
      "run": {
        "linkedCalls": 10,
        "freshCalls": 2,
        "closedInTime": true
      }
    },
    "change": {
      "prompt": "Create a 512-pixel material named Tide in a new package. Wire a teal uniform color node into a levels node. Save Tide.mcraft, reopen it and verify the connected nodes.",
      "files": [
        {
          "name": "Tide.mcraft",
          "path": "files/materialcraft/change/Tide.mcraft",
          "bytes": 1523,
          "sha256": "e0d276f5d9e0a93419d091a879380827b0e35aea2bca03854bc0e006906c2cf6"
        }
      ],
      "checked": "512 × 512 Tide graph with one teal source wired into the Levels input",
      "run": {
        "linkedCalls": 7,
        "freshCalls": 2,
        "closedInTime": true
      }
    },
    "difference": "Double both dimensions of the material.",
    "tip": "Create Tide in a new package. Set both width and height. Connect one teal uniform color to Levels. When creating a node already connects it, inspect the wire before adding another.",
    "inspect": "Open Tide and trace the Levels input to the teal color. Other nodes can be present in a new material."
  },
  {
    "id": "solidcraft",
    "name": "SolidCraft",
    "title": "Two thicknesses of a plate",
    "version": "0.79.0",
    "commit": "2a5802b76a56def7ff167bc2b7a1ebc9df84b025",
    "inputs": [],
    "first": {
      "prompt": "Sketch an 80 by 50 mm rectangle on XY in a new design and extrude it by 8 mm. Measure the volume and save Plate.sc. Reopen the model, change the extrusion to 10 mm, undo, then redo. Save the thicker plate as a separate Plate10.sc. Reopen the copy and check its volume. Keep the first file unchanged.",
      "files": [
        {
          "name": "Plate.sc",
          "path": "files/solidcraft/first/Plate.sc",
          "bytes": 33067,
          "sha256": "c473f00dd49ed65781090b72c9fe01eb8a2a6f6bb00d339dc41f9283921c97ec"
        },
        {
          "name": "Plate10.sc",
          "path": "files/solidcraft/first/Plate10.sc",
          "bytes": 33324,
          "sha256": "d3f3be20cc06a4633d17a43764930ff356bfa7a247deb7d7a64430126ad52fb2"
        }
      ],
      "checked": "Closed 80 × 50 plates at 8 and 10 mm, verified 32,000 and 40,000 mm³ with an editable extrusion",
      "run": {
        "linkedCalls": 19,
        "freshCalls": 5,
        "closedInTime": true
      }
    },
    "change": {
      "prompt": "Sketch a 90 by 36 mm rectangle on XY in a new design and extrude it by 8 mm. Measure the volume and save Plate.sc. Reopen the model, change the extrusion to 10 mm, undo, then redo. Save the thicker plate as a separate Plate10.sc. Reopen the copy and check its volume. Keep the first file unchanged.",
      "files": [
        {
          "name": "Plate.sc",
          "path": "files/solidcraft/change/Plate.sc",
          "bytes": 33984,
          "sha256": "44da1735762f5653fec212c983f504d7e255d8369deb63312e7bac4ffbdfa8a1"
        },
        {
          "name": "Plate10.sc",
          "path": "files/solidcraft/change/Plate10.sc",
          "bytes": 34243,
          "sha256": "3f8da4215356174454f5a1a76c7ecb042bf1066fe5fd7318ed9942ffc634fc9e"
        }
      ],
      "checked": "Closed 90 × 36 plates at 8 and 10 mm, verified 25,920 and 32,400 mm³ with an editable extrusion",
      "run": {
        "linkedCalls": 19,
        "freshCalls": 5,
        "closedInTime": true
      }
    },
    "difference": "Change the footprint and keep both thicknesses.",
    "tip": "Use the XY plane and start the rectangle at the origin. Measure the first body before saving. Edit its extrusion, undo, redo and save the thicker version under its own name.",
    "inspect": "Open each file separately. The volume is width × length × thickness. Check the sketch and extrusion in the history as well as both measurements."
  }
];
