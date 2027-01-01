"use strict";

// Loaded only by the compact launcher's linked exercise page. Nothing runs
// in the editor here. Every copied line is available for review in the page.
(() => {
  const guides = {
    "wordcraft": {
      "first": [
        "Use the linked WordCraft editor in a fresh project folder. Start by calling create_document now. Run the 6 tool calls in order. Read each reply before the next call.",
        "Use create_document for both paragraphs in one call. Replace $doc with the integer document ID in its reply. Once you open notes.docx inspect the reopened document.",
        "If a call fails, stop and explain the problem. Keep any files already saved.",
        "",
        "1. create_document {\"paragraphs\":[{\"text\":\"Field notes\",\"style\":\"Title\"},{\"text\":\"Bring water.\"}]}",
        "2. inspect_document {\"doc\":\"$doc\"}",
        "3. save_document {\"doc\":\"$doc\",\"path\":\"notes.docx\"}",
        "4. render_page {\"doc\":\"$doc\"}",
        "5. open_document {\"path\":\"notes.docx\"}",
        "6. inspect_document {}",
        "",
        "7. After step 6 succeeds, reply in plain text. Check the title and normal paragraph styles in the reopened file. Say what you could verify. No more tool calls."
      ],
      "change": [
        "Use the linked WordCraft editor in a fresh project folder. Start by calling create_document now. Run the 6 tool calls in order. Read each reply before the next call.",
        "Use create_document for both paragraphs in one call. Replace $doc with the integer document ID in its reply. Once you open notes.docx inspect the reopened document.",
        "If a call fails, stop and explain the problem. Keep any files already saved.",
        "",
        "1. create_document {\"paragraphs\":[{\"text\":\"Trail journal\",\"style\":\"Title\"},{\"text\":\"Pack a map.\"}]}",
        "2. inspect_document {\"doc\":\"$doc\"}",
        "3. save_document {\"doc\":\"$doc\",\"path\":\"notes.docx\"}",
        "4. render_page {\"doc\":\"$doc\"}",
        "5. open_document {\"path\":\"notes.docx\"}",
        "6. inspect_document {}",
        "",
        "7. After step 6 succeeds, reply in plain text. Check the title and normal paragraph styles in the reopened file. Say what you could verify. No more tool calls."
      ]
    },
    "gridcraft": {
      "first": [
        "Use the linked GridCraft editor in a fresh project folder. Run these 9 tool calls in order, once each. Read every reply.",
        "Match the workbook from step 1 in list_windows by its returned doc, or by its index and title on older versions. Replace $doc with that row's integer doc in all later calls. Focus can change. Always use that same doc and never use index as an ID.",
        "Before saving, confirm B4 contains =SUM(B2:B3) and returns 60. After opening, match the returned index to the same doc, check the saved path in inspect_workbook and verify B4 again. On any error, mismatch or ambiguous target, stop and explain it.",
        "",
        "1. new_workbook {}",
        "2. list_windows {}",
        "3. write_range {\"doc\":\"$doc\",\"range\":\"A1:B4\",\"values\":[[\"Item\",\"Cost\"],[\"Food\",40],[\"Travel\",20],[\"Total\",\"=SUM(B2:B3)\"]]}",
        "4. get_cell {\"doc\":\"$doc\",\"cell\":\"B4\"}",
        "5. save_workbook {\"doc\":\"$doc\",\"path\":\"budget.xlsx\"}",
        "6. open_workbook {\"path\":\"budget.xlsx\"}",
        "7. list_windows {}",
        "8. inspect_workbook {\"doc\":\"$doc\"}",
        "9. get_cell {\"doc\":\"$doc\",\"cell\":\"B4\"}",
        "",
        "10. After step 9 succeeds, reply in plain text. Report the formula and total. If alreadyOpen was true, say you checked the open workbook. A separate reader is needed to verify the saved file. No more tool calls."
      ],
      "change": [
        "Use the linked GridCraft editor in a fresh project folder. Run these 9 tool calls in order, once each. Read every reply.",
        "Match the workbook from step 1 in list_windows by its returned doc, or by its index and title on older versions. Replace $doc with that row's integer doc in all later calls. Focus can change. Always use that same doc and never use index as an ID.",
        "Before saving, confirm B4 contains =SUM(B2:B3) and returns 75. After opening, match the returned index to the same doc, check the saved path in inspect_workbook and verify B4 again. On any error, mismatch or ambiguous target, stop and explain it.",
        "",
        "1. new_workbook {}",
        "2. list_windows {}",
        "3. write_range {\"doc\":\"$doc\",\"range\":\"A1:B4\",\"values\":[[\"Item\",\"Cost\"],[\"Food\",40],[\"Travel\",35],[\"Total\",\"=SUM(B2:B3)\"]]}",
        "4. get_cell {\"doc\":\"$doc\",\"cell\":\"B4\"}",
        "5. save_workbook {\"doc\":\"$doc\",\"path\":\"budget.xlsx\"}",
        "6. open_workbook {\"path\":\"budget.xlsx\"}",
        "7. list_windows {}",
        "8. inspect_workbook {\"doc\":\"$doc\"}",
        "9. get_cell {\"doc\":\"$doc\",\"cell\":\"B4\"}",
        "",
        "10. After step 9 succeeds, reply in plain text. Report the formula and total. If alreadyOpen was true, say you checked the open workbook. A separate reader is needed to verify the saved file. No more tool calls."
      ]
    },
    "deckcraft": {
      "first": [
        "Use the linked editor in a fresh project folder. Run these 7 tool calls once, in order, using only the fields shown. Read each result before the next call.",
        "One create_presentation call makes both slides. It uses the title for slide one and the single entry in slides for slide two. After that call, inspect the slide count and continue to the save step. Do not add slides or text boxes. Step 6 selects slide two. Step 7 checks its text.",
        "If a call fails, stop and explain the problem. Keep any files already saved.",
        "",
        "1. create_presentation {\"title\":\"Gardens\",\"slides\":[{\"title\":\"Planning\",\"points\":[\"Check sunlight\",\"Plan irrigation\"]}]}",
        "2. inspect_document {}",
        "3. save_presentation {\"path\":\"garden.pptx\"}",
        "4. render_slide {\"slide\":1}",
        "5. open_presentation {\"path\":\"garden.pptx\"}",
        "6. go_to_slide {\"index\":1}",
        "7. inspect_slide {\"index\":1}",
        "",
        "8. After step 7 succeeds, reply in plain text. Confirm exactly two slides and the two requested editable lines on the second. Report any old or extra text. Say what you could verify. No more tool calls."
      ],
      "change": [
        "Use the linked editor in a fresh project folder. Run these 7 tool calls once, in order, using only the fields shown. Read each result before the next call.",
        "One create_presentation call makes both slides. It uses the title for slide one and the single entry in slides for slide two. After that call, inspect the slide count and continue to the save step. Do not add slides or text boxes. Step 6 selects slide two. Step 7 checks its text.",
        "If a call fails, stop and explain the problem. Keep any files already saved.",
        "",
        "1. create_presentation {\"title\":\"Gardens\",\"slides\":[{\"title\":\"Planning\",\"points\":[\"Collect seeds\",\"Label trays\"]}]}",
        "2. inspect_document {}",
        "3. save_presentation {\"path\":\"garden.pptx\"}",
        "4. render_slide {\"slide\":1}",
        "5. open_presentation {\"path\":\"garden.pptx\"}",
        "6. go_to_slide {\"index\":1}",
        "7. inspect_slide {\"index\":1}",
        "",
        "8. After step 7 succeeds, reply in plain text. Confirm exactly two slides and the two requested editable lines on the second. Report any old or extra text. Say what you could verify. No more tool calls."
      ]
    },
    "pdfcraft": {
      "first": [
        "Use the linked editor in a fresh project folder. Run these 5 tool calls once, in order, using only the fields shown. Read each result before the next call.",
        "Use the integer doc IDs from the two doc_open replies, without quotes. The examples show 1 for input.pdf in step 2 and 2 for copy.pdf in steps 4 and 5. Substitute the actual numbers if they differ. Read the original page count at step 1.",
        "If a call fails, stop and explain the problem. Keep any files already saved.",
        "",
        "1. doc_open {\"path\":\"input.pdf\"}",
        "2. tool_call {\"name\":\"page_extract\",\"arguments\":{\"doc\":1,\"pages\":[2],\"out\":\"copy.pdf\"}}",
        "3. doc_open {\"path\":\"copy.pdf\"}",
        "4. doc_inspect {\"doc\":2}",
        "5. text_extract {\"doc\":2}",
        "",
        "6. After step 5 succeeds, reply in plain text. Report the original page count, the page count of the copy and its heading. Mention any failed attempt."
      ],
      "change": [
        "Use the linked editor in a fresh project folder. Run these 5 tool calls once, in order, using only the fields shown. Read each result before the next call.",
        "Use the integer doc IDs from the two doc_open replies, without quotes. The examples show 1 for input.pdf in step 2 and 2 for copy.pdf in steps 4 and 5. Substitute the actual numbers if they differ. Read the original page count at step 1.",
        "If a call fails, stop and explain the problem. Keep any files already saved.",
        "",
        "1. doc_open {\"path\":\"input.pdf\"}",
        "2. tool_call {\"name\":\"page_extract\",\"arguments\":{\"doc\":1,\"pages\":[1],\"out\":\"copy.pdf\"}}",
        "3. doc_open {\"path\":\"copy.pdf\"}",
        "4. doc_inspect {\"doc\":2}",
        "5. text_extract {\"doc\":2}",
        "",
        "6. After step 5 succeeds, reply in plain text. Report the original page count, the page count of the copy and its heading. Mention any failed attempt."
      ]
    },
    "photocraft": {
      "first": [
        "Use a fresh PhotoCraft window in the project folder. Start with agent_folders. Run these 11 tool calls once, in order. Read each result before the next call.",
        "The folders in step 1 describe access. Keep all paths relative to the project folder. Compare the colored rectangle on the white canvas in the two previews from steps 3 and 9. Flip the whole canvas only once. The PNG flattens both layers by design. Leave the editable project active.",
        "If a call fails, stop and explain the problem. Keep any files already saved.",
        "",
        "1. agent_folders {}",
        "2. doc_open {\"path\":\"Sample.png\"}",
        "3. render_preview {}",
        "4. command_run {\"id\":\"layer.duplicate\",\"params\":{}}",
        "5. command_run {\"id\":\"image.imageRotation.flipCanvasHorizontal\",\"params\":{}}",
        "6. doc_export {\"path\":\"Canvas.png\"}",
        "7. doc_save {\"path\":\"Canvas.pcraft\"}",
        "8. doc_open {\"path\":\"Canvas.png\"}",
        "9. render_preview {}",
        "10. doc_open {\"path\":\"Canvas.pcraft\"}",
        "11. doc_inspect {}",
        "",
        "12. After step 11 succeeds, reply in plain text. Report the two filenames and layer count. Compare the rectangle’s position before and after the flip. If either preview was unavailable, say so. Keep Sample.png unchanged."
      ],
      "change": [
        "Use a fresh PhotoCraft window in the project folder. Start with agent_folders. Run these 11 tool calls once, in order. Read each result before the next call.",
        "The folders in step 1 describe access. Keep all paths relative to the project folder. Compare the colored rectangle on the white canvas in the two previews from steps 3 and 9. Flip the whole canvas only once. The PNG flattens both layers by design. Leave the editable project active.",
        "If a call fails, stop and explain the problem. Keep any files already saved.",
        "",
        "1. agent_folders {}",
        "2. doc_open {\"path\":\"Sample.png\"}",
        "3. render_preview {}",
        "4. command_run {\"id\":\"layer.duplicate\",\"params\":{}}",
        "5. command_run {\"id\":\"image.imageRotation.flipCanvasVertical\",\"params\":{}}",
        "6. doc_export {\"path\":\"Canvas.png\"}",
        "7. doc_save {\"path\":\"Canvas.pcraft\"}",
        "8. doc_open {\"path\":\"Canvas.png\"}",
        "9. render_preview {}",
        "10. doc_open {\"path\":\"Canvas.pcraft\"}",
        "11. doc_inspect {}",
        "",
        "12. After step 11 succeeds, reply in plain text. Report the two filenames and layer count. Compare the rectangle’s position before and after the flip. If either preview was unavailable, say so. Keep Sample.png unchanged."
      ]
    },
    "vectorcraft": {
      "first": [
        "Use the linked editor in a fresh project folder. Run these 7 tool calls once, in order, using only the fields shown. Read each result before the next call.",
        "The SVG already has a shape. Add exactly one ellipse using the supplied x and y as the top left of its bounds.",
        "If a call fails, stop and explain the problem. Keep any files already saved.",
        "",
        "1. open_file {\"path\":\"Shape.svg\"}",
        "2. draw_shape {\"shape\":\"ellipse\",\"x\":140,\"y\":56,\"width\":48,\"height\":48,\"fill\":\"#008080\"}",
        "3. doc_inspect {}",
        "4. save_file {\"path\":\"Badge.vectorcraft\"}",
        "5. export {\"path\":\"Badge.svg\"}",
        "6. open_file {\"path\":\"Badge.vectorcraft\"}",
        "7. doc_inspect {}",
        "",
        "8. After step 7 succeeds, reply in plain text. Check the new ellipse position and the existing shape after reopening the native file. Say what you could verify. No more tool calls."
      ],
      "change": [
        "Use the linked editor in a fresh project folder. Run these 7 tool calls once, in order, using only the fields shown. Read each result before the next call.",
        "The SVG already has a shape. Add exactly one ellipse using the supplied x and y as the top left of its bounds.",
        "If a call fails, stop and explain the problem. Keep any files already saved.",
        "",
        "1. open_file {\"path\":\"Shape.svg\"}",
        "2. draw_shape {\"shape\":\"ellipse\",\"x\":120,\"y\":50,\"width\":48,\"height\":48,\"fill\":\"#008080\"}",
        "3. doc_inspect {}",
        "4. save_file {\"path\":\"Badge.vectorcraft\"}",
        "5. export {\"path\":\"Badge.svg\"}",
        "6. open_file {\"path\":\"Badge.vectorcraft\"}",
        "7. doc_inspect {}",
        "",
        "8. After step 7 succeeds, reply in plain text. Check the new ellipse position and the existing shape after reopening the native file. Say what you could verify. No more tool calls."
      ]
    },
    "designcraft": {
      "first": [
        "Use the linked editor in a fresh project folder. Run these 7 tool calls once, in order, using only the fields shown. Read each result before the next call.",
        "Call batch once. In that batch send \"$0.story\" exactly as shown. A reply with completed equal to 6 means all text and styling are in place. Move to render_page. After reopening replace $story with the story ID in the reopened document.",
        "If a call fails, stop and explain the problem. Keep any files already saved.",
        "",
        "1. new_document {\"preset\":\"A4\",\"margins\":36,\"pages\":1}",
        "2. batch {\"commands\":[{\"command\":\"frame.create\",\"params\":{\"content\":\"text\",\"rect\":[36,314,559,520],\"text\":\"Spring Fair\\nSaturday in the park\"}},{\"command\":\"text.select\",\"params\":{\"story\":\"$0.story\",\"anchor\":0,\"focus\":32}},{\"command\":\"type.char\",\"params\":{\"attrs\":{\"size\":26}}},{\"command\":\"type.para\",\"params\":{\"attrs\":{\"align\":\"center\"}}},{\"command\":\"text.select\",\"params\":{\"story\":\"$0.story\",\"anchor\":0,\"focus\":11}},{\"command\":\"type.char\",\"params\":{\"attrs\":{\"size\":60,\"fontStyle\":\"Bold\"}}}]}",
        "3. render_page {\"page\":0}",
        "4. save_document {\"path\":\"Fair.designcraft\"}",
        "5. open_document {\"path\":\"Fair.designcraft\"}",
        "6. inspect_document {}",
        "7. get_story {\"story\":\"$story\"}",
        "",
        "8. After step 7 succeeds, reply in plain text. Check both lines, alignment and title size. Say what you could verify. No more tool calls."
      ],
      "change": [
        "Use the linked editor in a fresh project folder. Run these 7 tool calls once, in order, using only the fields shown. Read each result before the next call.",
        "Call batch once. In that batch send \"$0.story\" exactly as shown. A reply with completed equal to 6 means all text and styling are in place. Move to render_page. After reopening replace $story with the story ID in the reopened document.",
        "If a call fails, stop and explain the problem. Keep any files already saved.",
        "",
        "1. new_document {\"preset\":\"A4\",\"margins\":36,\"pages\":1}",
        "2. batch {\"commands\":[{\"command\":\"frame.create\",\"params\":{\"content\":\"text\",\"rect\":[36,314,559,520],\"text\":\"Winter Walk\\nSaturday in the park\"}},{\"command\":\"text.select\",\"params\":{\"story\":\"$0.story\",\"anchor\":0,\"focus\":32}},{\"command\":\"type.char\",\"params\":{\"attrs\":{\"size\":26}}},{\"command\":\"type.para\",\"params\":{\"attrs\":{\"align\":\"center\"}}},{\"command\":\"text.select\",\"params\":{\"story\":\"$0.story\",\"anchor\":0,\"focus\":11}},{\"command\":\"type.char\",\"params\":{\"attrs\":{\"size\":60,\"fontStyle\":\"Bold\"}}}]}",
        "3. render_page {\"page\":0}",
        "4. save_document {\"path\":\"Fair.designcraft\"}",
        "5. open_document {\"path\":\"Fair.designcraft\"}",
        "6. inspect_document {}",
        "7. get_story {\"story\":\"$story\"}",
        "",
        "8. After step 7 succeeds, reply in plain text. Check both lines, alignment and title size. Say what you could verify. No more tool calls."
      ]
    },
    "figcraft": {
      "first": [
        "Use a newly launched FigCraft window in a fresh project folder. Start with inspect_document. Run these 8 tool calls once, in order. Read each result before the next call.",
        "Check that step 1 reports zero documents. If a document is already open, stop before step 2. Replace $id with the integer frame ID from step 3. Compare the heading and its parent before saving and after reopening.",
        "If a call fails, stop and explain the problem. Keep any files already saved.",
        "",
        "1. inspect_document {}",
        "2. run_command {\"command\":\"file.new\",\"params\":{}}",
        "3. create_node {\"type\":\"frame\",\"name\":\"Welcome card\",\"x\":0,\"y\":0,\"width\":320,\"height\":180}",
        "4. create_node {\"type\":\"text\",\"parent\":\"$id\",\"x\":28,\"y\":65,\"name\":\"Greeting\",\"text\":\"Welcome home\"}",
        "5. inspect_document {\"depth\":4}",
        "6. save_file {\"path\":\"Card.figcraft\"}",
        "7. open_file {\"path\":\"Card.figcraft\"}",
        "8. inspect_document {\"depth\":4}",
        "",
        "9. After step 8 succeeds, reply in plain text. Confirm the heading text and parent frame after reopening. Say what you could verify. No more tool calls."
      ],
      "change": [
        "Use a newly launched FigCraft window in a fresh project folder. Start with inspect_document. Run these 8 tool calls once, in order. Read each result before the next call.",
        "Check that step 1 reports zero documents. If a document is already open, stop before step 2. Replace $id with the integer frame ID from step 3. Compare the heading and its parent before saving and after reopening.",
        "If a call fails, stop and explain the problem. Keep any files already saved.",
        "",
        "1. inspect_document {}",
        "2. run_command {\"command\":\"file.new\",\"params\":{}}",
        "3. create_node {\"type\":\"frame\",\"name\":\"Welcome card\",\"x\":0,\"y\":0,\"width\":320,\"height\":180}",
        "4. create_node {\"type\":\"text\",\"parent\":\"$id\",\"x\":28,\"y\":65,\"name\":\"Greeting\",\"text\":\"Good morning\"}",
        "5. inspect_document {\"depth\":4}",
        "6. save_file {\"path\":\"Card.figcraft\"}",
        "7. open_file {\"path\":\"Card.figcraft\"}",
        "8. inspect_document {\"depth\":4}",
        "",
        "9. After step 8 succeeds, reply in plain text. Confirm the heading text and parent frame after reopening. Say what you could verify. No more tool calls."
      ]
    },
    "cadcraft": {
      "first": [
        "Use the linked editor in a fresh project folder. Run these 7 tool calls once, in order, using only the fields shown. Read each result before the next call.",
        "Create the metric drawing once. One rectangle and one circle complete the drawing. Follow with the save and reopen steps.",
        "If a call fails, stop and explain the problem. Keep any files already saved.",
        "",
        "1. new_drawing {\"metric\":true}",
        "2. execute {\"command\":\"rectang\",\"params\":{\"p1\":[0,0],\"p2\":[80,50]}}",
        "3. execute {\"command\":\"circle\",\"params\":{\"center\":[20,25],\"radius\":6}}",
        "4. inspect_drawing {}",
        "5. save {\"path\":\"Plan.dxf\"}",
        "6. open {\"path\":\"Plan.dxf\"}",
        "7. inspect_drawing {}",
        "",
        "8. After step 7 succeeds, reply in plain text. Verify the object count and circle radius. Say what you could verify. No more tool calls."
      ],
      "change": [
        "Use the linked editor in a fresh project folder. Run these 7 tool calls once, in order, using only the fields shown. Read each result before the next call.",
        "Create the metric drawing once. One rectangle and one circle complete the drawing. Follow with the save and reopen steps.",
        "If a call fails, stop and explain the problem. Keep any files already saved.",
        "",
        "1. new_drawing {\"metric\":true}",
        "2. execute {\"command\":\"rectang\",\"params\":{\"p1\":[0,0],\"p2\":[80,50]}}",
        "3. execute {\"command\":\"circle\",\"params\":{\"center\":[20,25],\"radius\":8}}",
        "4. inspect_drawing {}",
        "5. save {\"path\":\"Plan.dxf\"}",
        "6. open {\"path\":\"Plan.dxf\"}",
        "7. inspect_drawing {}",
        "",
        "8. After step 7 succeeds, reply in plain text. Verify the object count and circle radius. Say what you could verify. No more tool calls."
      ]
    },
    "anicraft": {
      "first": [
        "Use the linked editor in a fresh project folder. Run these 11 tool calls once, in order, using only the fields shown. Read each result before the next call.",
        "The project starts with one frame. Add 95 frames at step 4. Check for 96 frames at step 7 before rendering the last frame at index 95.",
        "If a call fails, stop and explain the problem. Keep any files already saved.",
        "",
        "1. anicraft_run {\"command\":\"file.new\",\"params\":{\"width\":960,\"height\":540,\"fps\":24}}",
        "2. anicraft_run {\"command\":\"doc.set_stage\",\"params\":{\"width\":960,\"height\":540,\"fps\":24,\"background\":\"#12273d\"}}",
        "3. anicraft_run {\"command\":\"draw.ellipse\",\"params\":{\"x\":100,\"y\":80,\"w\":70,\"h\":70,\"fill\":\"#ffd276\",\"object\":true}}",
        "4. anicraft_run {\"command\":\"timeline.insert_frame\",\"params\":{\"frame\":0,\"count\":95}}",
        "5. anicraft_run {\"command\":\"timeline.create_motion_tween\",\"params\":{\"frame\":0}}",
        "6. anicraft_run {\"command\":\"motion.set_key\",\"params\":{\"frame\":95,\"property\":\"x\",\"value\":740}}",
        "7. anicraft_document {}",
        "8. anicraft_render {\"frame\":95,\"scale\":0.5}",
        "9. anicraft_run {\"command\":\"file.save\",\"params\":{\"path\":\"Lantern.anicraft\"}}",
        "10. anicraft_run {\"command\":\"file.open\",\"params\":{\"path\":\"Lantern.anicraft\"}}",
        "11. anicraft_document {}",
        "",
        "12. After step 11 succeeds, reply in plain text. Check the frame count and rate after reopening. Say what you could verify. No more tool calls."
      ],
      "change": [
        "Use the linked editor in a fresh project folder. Run these 11 tool calls once, in order, using only the fields shown. Read each result before the next call.",
        "The project starts with one frame. Add 95 frames at step 4. Check for 96 frames at step 7 before rendering the last frame at index 95.",
        "If a call fails, stop and explain the problem. Keep any files already saved.",
        "",
        "1. anicraft_run {\"command\":\"file.new\",\"params\":{\"width\":960,\"height\":540,\"fps\":30}}",
        "2. anicraft_run {\"command\":\"doc.set_stage\",\"params\":{\"width\":960,\"height\":540,\"fps\":30,\"background\":\"#12273d\"}}",
        "3. anicraft_run {\"command\":\"draw.ellipse\",\"params\":{\"x\":100,\"y\":80,\"w\":70,\"h\":70,\"fill\":\"#ffd276\",\"object\":true}}",
        "4. anicraft_run {\"command\":\"timeline.insert_frame\",\"params\":{\"frame\":0,\"count\":95}}",
        "5. anicraft_run {\"command\":\"timeline.create_motion_tween\",\"params\":{\"frame\":0}}",
        "6. anicraft_run {\"command\":\"motion.set_key\",\"params\":{\"frame\":95,\"property\":\"x\",\"value\":740}}",
        "7. anicraft_document {}",
        "8. anicraft_render {\"frame\":95,\"scale\":0.5}",
        "9. anicraft_run {\"command\":\"file.save\",\"params\":{\"path\":\"Lantern.anicraft\"}}",
        "10. anicraft_run {\"command\":\"file.open\",\"params\":{\"path\":\"Lantern.anicraft\"}}",
        "11. anicraft_document {}",
        "",
        "12. After step 11 succeeds, reply in plain text. Check the frame count and rate after reopening. Say what you could verify. No more tool calls."
      ]
    },
    "filmcraft": {
      "first": [
        "Use the linked FilmCraft editor in a fresh project folder. Run these 8 tool calls in order. Read each result before continuing.",
        "Use command_run for steps 1 to 3. At step 4 switch to the separate render_frame tool for the preview. Use command_run again for steps 5 and 6. Finish with the two inspection tools.",
        "If a call fails, stop and explain the problem. Keep any files already saved.",
        "",
        "1. command_run {\"id\":\"file.newProject\",\"params\":{\"name\":\"First light\"}}",
        "2. command_run {\"id\":\"file.newSequence\",\"params\":{\"name\":\"Opening\",\"fps\":24,\"video\":1,\"audio\":1,\"width\":640,\"height\":360}}",
        "3. command_run {\"id\":\"graphics.newText\",\"params\":{\"text\":\"First light\",\"size\":64,\"position\":[175,201]}}",
        "4. render_frame {\"seconds\":0,\"max_side\":320}",
        "5. command_run {\"id\":\"file.saveAs\",\"params\":{\"path\":\"Opening.fcproj\"}}",
        "6. command_run {\"id\":\"file.open\",\"params\":{\"path\":\"Opening.fcproj\"}}",
        "7. project_inspect {}",
        "8. sequence_inspect {}",
        "",
        "9. After step 8 succeeds, reply in plain text. Confirm one sequence and the requested editable title. Say what you could verify. No more tool calls."
      ],
      "change": [
        "Use the linked FilmCraft editor in a fresh project folder. Run these 8 tool calls in order. Read each result before continuing.",
        "Use command_run for steps 1 to 3. At step 4 switch to the separate render_frame tool for the preview. Use command_run again for steps 5 and 6. Finish with the two inspection tools.",
        "If a call fails, stop and explain the problem. Keep any files already saved.",
        "",
        "1. command_run {\"id\":\"file.newProject\",\"params\":{\"name\":\"Quiet sky\"}}",
        "2. command_run {\"id\":\"file.newSequence\",\"params\":{\"name\":\"Opening\",\"fps\":24,\"video\":1,\"audio\":1,\"width\":640,\"height\":360}}",
        "3. command_run {\"id\":\"graphics.newText\",\"params\":{\"text\":\"Quiet sky\",\"size\":64,\"position\":[175,201]}}",
        "4. render_frame {\"seconds\":0,\"max_side\":320}",
        "5. command_run {\"id\":\"file.saveAs\",\"params\":{\"path\":\"Opening.fcproj\"}}",
        "6. command_run {\"id\":\"file.open\",\"params\":{\"path\":\"Opening.fcproj\"}}",
        "7. project_inspect {}",
        "8. sequence_inspect {}",
        "",
        "9. After step 8 succeeds, reply in plain text. Confirm one sequence and the requested editable title. Say what you could verify. No more tool calls."
      ]
    },
    "soundcraft": {
      "first": [
        "Use the linked SoundCraft editor in a fresh project folder. Run these 7 tool calls once, in order. Read each reply before the next call.",
        "Start with the new_session tool. Use execute with track.new twice, once for each name. Leave the tracks empty. After open_session, use inspect_session to read the tracks in order.",
        "If a call fails, stop and explain the problem. Keep any files already saved.",
        "",
        "1. new_session {\"name\":\"Voices\"}",
        "2. execute {\"command\":\"track.new\",\"params\":{\"name\":\"Host\"}}",
        "3. execute {\"command\":\"track.new\",\"params\":{\"name\":\"Guest\"}}",
        "4. inspect_session {}",
        "5. save_session {\"path\":\"Voices.scraft\"}",
        "6. open_session {\"path\":\"Voices.scraft\"}",
        "7. inspect_session {\"detail\":\"summary\"}",
        "",
        "8. After step 7 succeeds, reply in plain text. Verify both track names and their order in the reopened session. Say what you could verify. No more tool calls."
      ],
      "change": [
        "Use the linked SoundCraft editor in a fresh project folder. Run these 7 tool calls once, in order. Read each reply before the next call.",
        "Start with the new_session tool. Use execute with track.new twice, once for each name. Leave the tracks empty. After open_session, use inspect_session to read the tracks in order.",
        "If a call fails, stop and explain the problem. Keep any files already saved.",
        "",
        "1. new_session {\"name\":\"Voices\"}",
        "2. execute {\"command\":\"track.new\",\"params\":{\"name\":\"Guide\"}}",
        "3. execute {\"command\":\"track.new\",\"params\":{\"name\":\"Visitor\"}}",
        "4. inspect_session {}",
        "5. save_session {\"path\":\"Voices.scraft\"}",
        "6. open_session {\"path\":\"Voices.scraft\"}",
        "7. inspect_session {\"detail\":\"summary\"}",
        "",
        "8. After step 7 succeeds, reply in plain text. Verify both track names and their order in the reopened session. Say what you could verify. No more tool calls."
      ]
    },
    "lightcraft": {
      "first": [
        "Use the linked editor in a fresh project folder. Run these 8 tool calls once, in order, using only the fields shown. Read each result before the next call.",
        "Apply the exposure once. Import the exported proof and check its dimensions. For step 8 use the numeric photo ID from imported[0] in step 6. Substitute the actual number if it differs from 26.",
        "If a call fails, stop and explain the problem. Keep any files already saved.",
        "",
        "1. import {\"paths\":[\"Sample.png\"]}",
        "2. query_photos {}",
        "3. set_develop {\"values\":{\"light.exposure\":0.5}}",
        "4. get_develop {}",
        "5. export {\"path\":\"Proof.png\",\"format\":\"png\",\"longEdge\":120,\"conflict\":\"overwrite\"}",
        "6. import {\"paths\":[\"Proof.png\"]}",
        "7. query_photos {}",
        "8. render_preview {\"id\":26,\"max_side\":120}",
        "",
        "9. After step 8 succeeds, reply in plain text. In one sentence give only the saved proof’s width and height, the main shape’s color and where it appears (which quadrant). If the image is missing, say so. No more tool calls."
      ],
      "change": [
        "Use the linked editor in a fresh project folder. Run these 8 tool calls once, in order, using only the fields shown. Read each result before the next call.",
        "Apply the exposure once. Import the exported proof and check its dimensions. For step 8 use the numeric photo ID from imported[0] in step 6. Substitute the actual number if it differs from 26.",
        "If a call fails, stop and explain the problem. Keep any files already saved.",
        "",
        "1. import {\"paths\":[\"Sample.png\"]}",
        "2. query_photos {}",
        "3. set_develop {\"values\":{\"light.exposure\":0.5}}",
        "4. get_develop {}",
        "5. export {\"path\":\"Proof.png\",\"format\":\"png\",\"longEdge\":150,\"conflict\":\"overwrite\"}",
        "6. import {\"paths\":[\"Proof.png\"]}",
        "7. query_photos {}",
        "8. render_preview {\"id\":26,\"max_side\":150}",
        "",
        "9. After step 8 succeeds, reply in plain text. In one sentence give only the saved proof’s width and height, the main shape’s color and where it appears (which quadrant). If the image is missing, say so. No more tool calls."
      ]
    },
    "effectcraft": {
      "first": [
        "Use the linked editor in a fresh project folder. Run these 9 tool calls once, in order, using only the fields shown. Read each result before the next call.",
        "Create exactly one white title. Address the composition by its name Greeting and the text layer by its name Welcome. Call add_keyframe directly once with both positions.",
        "If a call fails, stop and explain the problem. Keep any files already saved.",
        "",
        "1. open_project {\"new\":true}",
        "2. execute_command {\"command\":\"comp.new\",\"params\":{\"name\":\"Greeting\",\"width\":640,\"height\":360,\"frameRate\":24,\"duration\":4}}",
        "3. execute_command {\"command\":\"layer.newText\",\"params\":{\"text\":\"Welcome\",\"size\":62,\"fill\":\"#ffffff\"}}",
        "4. add_keyframe {\"layer\":\"Welcome\",\"path\":\"transform/position\",\"keys\":[{\"time\":0,\"value\":[-180,180]},{\"time\":1.5,\"value\":[320,180]}],\"interpolation\":\"easyEase\",\"comp\":\"Greeting\"}",
        "5. render_frame {\"time\":1.5,\"max_side\":320,\"comp\":\"Greeting\"}",
        "6. save_project {\"path\":\"Hello.ecproj\"}",
        "7. open_project {\"path\":\"Hello.ecproj\"}",
        "8. doc_inspect {}",
        "9. get_property {\"layer\":\"Welcome\",\"path\":\"transform/position\",\"time\":1.5,\"comp\":\"Greeting\"}",
        "",
        "10. After step 9 succeeds, reply in plain text. Confirm the saved title, the two position keys and the time of the second key. Say what you could verify. No more tool calls."
      ],
      "change": [
        "Use the linked editor in a fresh project folder. Run these 9 tool calls once, in order, using only the fields shown. Read each result before the next call.",
        "Create exactly one white title. Address the composition by its name Greeting and the text layer by its name Sunrise. Call add_keyframe directly once with both positions.",
        "If a call fails, stop and explain the problem. Keep any files already saved.",
        "",
        "1. open_project {\"new\":true}",
        "2. execute_command {\"command\":\"comp.new\",\"params\":{\"name\":\"Greeting\",\"width\":640,\"height\":360,\"frameRate\":24,\"duration\":4}}",
        "3. execute_command {\"command\":\"layer.newText\",\"params\":{\"text\":\"Sunrise\",\"size\":62,\"fill\":\"#ffffff\"}}",
        "4. add_keyframe {\"layer\":\"Sunrise\",\"path\":\"transform/position\",\"keys\":[{\"time\":0,\"value\":[-180,180]},{\"time\":1.5,\"value\":[320,180]}],\"interpolation\":\"easyEase\",\"comp\":\"Greeting\"}",
        "5. render_frame {\"time\":1.5,\"max_side\":320,\"comp\":\"Greeting\"}",
        "6. save_project {\"path\":\"Hello.ecproj\"}",
        "7. open_project {\"path\":\"Hello.ecproj\"}",
        "8. doc_inspect {}",
        "9. get_property {\"layer\":\"Sunrise\",\"path\":\"transform/position\",\"time\":1.5,\"comp\":\"Greeting\"}",
        "",
        "10. After step 9 succeeds, reply in plain text. Confirm the saved title, the two position keys and the time of the second key. Say what you could verify. No more tool calls."
      ]
    },
    "texturecraft": {
      "first": [
        "Use the linked editor in a fresh project folder. Run these 6 tool calls once, in order, using only the fields shown. Read each result before the next call.",
        "Use the coordinates in the 480 × 360 viewport. Set both fields in paint_stroke. Brush hardness is 50 on a scale of 0 to 100. Surface roughness is 0.4 on a scale of 0 to 1. Check for a positive stamp count and render the reopened sphere with viewport_screenshot.",
        "If a call fails, stop and explain the problem. Keep any files already saved.",
        "",
        "1. project_new {\"mesh\":\"sphere\",\"resolution\":256,\"name\":\"Swatch\"}",
        "2. paint_stroke {\"viewport\":[480,360],\"points\":[[184,180],[210,172],[235,164],[264,170],[290,174]],\"color\":\"#008080\",\"hardness\":50,\"roughness\":0.4,\"size\":16}",
        "3. project_save {\"path\":\"Swatch.tcraft\"}",
        "4. project_open {\"path\":\"Swatch.tcraft\"}",
        "5. session_inspect {}",
        "6. viewport_screenshot {\"view\":\"3d\"}",
        "",
        "7. After step 6 succeeds, reply in plain text. Check that the stroke appears in teal across the middle of the reopened sphere. Say what you could verify. No more tool calls."
      ],
      "change": [
        "Use the linked editor in a fresh project folder. Run these 6 tool calls once, in order, using only the fields shown. Read each result before the next call.",
        "Use the coordinates in the 480 × 360 viewport. Set both fields in paint_stroke. Brush hardness is 50 on a scale of 0 to 100. Surface roughness is 0.4 on a scale of 0 to 1. Check for a positive stamp count and render the reopened sphere with viewport_screenshot.",
        "If a call fails, stop and explain the problem. Keep any files already saved.",
        "",
        "1. project_new {\"mesh\":\"sphere\",\"resolution\":512,\"name\":\"Swatch\"}",
        "2. paint_stroke {\"viewport\":[480,360],\"points\":[[184,180],[210,172],[235,164],[264,170],[290,174]],\"color\":\"#008080\",\"hardness\":50,\"roughness\":0.4,\"size\":16}",
        "3. project_save {\"path\":\"Swatch.tcraft\"}",
        "4. project_open {\"path\":\"Swatch.tcraft\"}",
        "5. session_inspect {}",
        "6. viewport_screenshot {\"view\":\"3d\"}",
        "",
        "7. After step 6 succeeds, reply in plain text. Check that the stroke appears in teal across the middle of the reopened sphere. Say what you could verify. No more tool calls."
      ]
    },
    "materialcraft": {
      "first": [
        "Use the linked editor in a fresh project folder. Run these 7 tool calls once, in order, using only the fields shown. Read each result before the next call.",
        "Start with graph_new and set document to null. Replace $id and $levels with the integer node IDs from steps 2 and 3. After package_open returns the graph from disk, always call session_inspect {} in step 7 to check the active window too. Compare those two results before answering.",
        "If a call fails, stop and explain the problem. Keep any files already saved.",
        "",
        "1. graph_new {\"name\":\"Tide\",\"kind\":\"material\",\"size\":256,\"newPackage\":true,\"height\":256,\"document\":null}",
        "2. node_add {\"def\":\"uniform\",\"at\":[0,0],\"params\":{\"color\":\"#008080\"}}",
        "3. node_add {\"def\":\"levels\",\"at\":[280,0]}",
        "4. node_connect {\"from\":\"$id\",\"to\":\"$levels\"}",
        "5. package_save {\"path\":\"Tide.mcraft\"}",
        "6. package_open {\"path\":\"Tide.mcraft\"}",
        "7. session_inspect {}",
        "",
        "8. After step 7 succeeds, reply in plain text. Report whether the graph on disk and the active graph match. Compare size, the new uniform node’s params.color.v and both ends of the connection to Levels. Identify the two new nodes by ID."
      ],
      "change": [
        "Use the linked editor in a fresh project folder. Run these 7 tool calls once, in order, using only the fields shown. Read each result before the next call.",
        "Start with graph_new and set document to null. Replace $id and $levels with the integer node IDs from steps 2 and 3. After package_open returns the graph from disk, always call session_inspect {} in step 7 to check the active window too. Compare those two results before answering.",
        "If a call fails, stop and explain the problem. Keep any files already saved.",
        "",
        "1. graph_new {\"name\":\"Tide\",\"kind\":\"material\",\"size\":512,\"newPackage\":true,\"height\":512,\"document\":null}",
        "2. node_add {\"def\":\"uniform\",\"at\":[0,0],\"params\":{\"color\":\"#008080\"}}",
        "3. node_add {\"def\":\"levels\",\"at\":[280,0]}",
        "4. node_connect {\"from\":\"$id\",\"to\":\"$levels\"}",
        "5. package_save {\"path\":\"Tide.mcraft\"}",
        "6. package_open {\"path\":\"Tide.mcraft\"}",
        "7. session_inspect {}",
        "",
        "8. After step 7 succeeds, reply in plain text. Report whether the graph on disk and the active graph match. Compare size, the new uniform node’s params.color.v and both ends of the connection to Levels. Identify the two new nodes by ID."
      ]
    },
    "solidcraft": {
      "first": [
        "Use the linked editor in a fresh project folder. Run these 18 tool calls once, in order, using only the fields shown. Read each result before the next call.",
        "Use execute for all 18 calls. Start in the empty linked design. Check the extrusion name in step 9 and substitute it in step 10 if it differs from Extrude1. Keep \"extent.distance\" as one key. For doc.open at step 8 pass params {\"path\":\"Plate.sc\"}. For doc.open at step 17 pass params {\"path\":\"Plate10.sc\"}.",
        "If a call fails, stop and explain the problem. Keep any files already saved.",
        "",
        "1. execute {\"command\":\"document.inspect\"}",
        "2. execute {\"command\":\"sketch.create\",\"params\":{\"plane\":\"XY\"}}",
        "3. execute {\"command\":\"sketch.rectangle.two_point\",\"params\":{\"p0\":[0,0],\"p1\":[80,50]}}",
        "4. execute {\"command\":\"sketch.finish\"}",
        "5. execute {\"command\":\"solid.extrude\",\"params\":{\"distance\":8}}",
        "6. execute {\"command\":\"inspect.measure\"}",
        "7. execute {\"command\":\"file.save\",\"params\":{\"path\":\"Plate.sc\"}}",
        "8. execute {\"command\":\"doc.open\",\"params\":{\"path\":\"Plate.sc\"}}",
        "9. execute {\"command\":\"document.inspect\"}",
        "10. execute {\"command\":\"timeline.edit\",\"params\":{\"feature\":\"Extrude1\",\"set\":{\"extent.distance\":10}}}",
        "11. execute {\"command\":\"inspect.measure\"}",
        "12. execute {\"command\":\"edit.undo\"}",
        "13. execute {\"command\":\"inspect.measure\"}",
        "14. execute {\"command\":\"edit.redo\"}",
        "15. execute {\"command\":\"inspect.measure\"}",
        "16. execute {\"command\":\"file.save\",\"params\":{\"path\":\"Plate10.sc\"}}",
        "17. execute {\"command\":\"doc.open\",\"params\":{\"path\":\"Plate10.sc\"}}",
        "18. execute {\"command\":\"inspect.measure\"}",
        "",
        "19. After step 18 succeeds, reply in plain text. Compare the five volumes from steps 6, 11, 13, 15 and 18 in cubic millimeters. Name each file. Stop after the final measurement."
      ],
      "change": [
        "Use the linked editor in a fresh project folder. Run these 18 tool calls once, in order, using only the fields shown. Read each result before the next call.",
        "Use execute for all 18 calls. Start in the empty linked design. Check the extrusion name in step 9 and substitute it in step 10 if it differs from Extrude1. Keep \"extent.distance\" as one key. For doc.open at step 8 pass params {\"path\":\"Plate.sc\"}. For doc.open at step 17 pass params {\"path\":\"Plate10.sc\"}.",
        "If a call fails, stop and explain the problem. Keep any files already saved.",
        "",
        "1. execute {\"command\":\"document.inspect\"}",
        "2. execute {\"command\":\"sketch.create\",\"params\":{\"plane\":\"XY\"}}",
        "3. execute {\"command\":\"sketch.rectangle.two_point\",\"params\":{\"p0\":[0,0],\"p1\":[90,36]}}",
        "4. execute {\"command\":\"sketch.finish\"}",
        "5. execute {\"command\":\"solid.extrude\",\"params\":{\"distance\":8}}",
        "6. execute {\"command\":\"inspect.measure\"}",
        "7. execute {\"command\":\"file.save\",\"params\":{\"path\":\"Plate.sc\"}}",
        "8. execute {\"command\":\"doc.open\",\"params\":{\"path\":\"Plate.sc\"}}",
        "9. execute {\"command\":\"document.inspect\"}",
        "10. execute {\"command\":\"timeline.edit\",\"params\":{\"feature\":\"Extrude1\",\"set\":{\"extent.distance\":10}}}",
        "11. execute {\"command\":\"inspect.measure\"}",
        "12. execute {\"command\":\"edit.undo\"}",
        "13. execute {\"command\":\"inspect.measure\"}",
        "14. execute {\"command\":\"edit.redo\"}",
        "15. execute {\"command\":\"inspect.measure\"}",
        "16. execute {\"command\":\"file.save\",\"params\":{\"path\":\"Plate10.sc\"}}",
        "17. execute {\"command\":\"doc.open\",\"params\":{\"path\":\"Plate10.sc\"}}",
        "18. execute {\"command\":\"inspect.measure\"}",
        "",
        "19. After step 18 succeeds, reply in plain text. Compare the five volumes from steps 6, 11, 13, 15 and 18 in cubic millimeters. Name each file. Stop after the final measurement."
      ]
    }
  };

  const byId = id => document.getElementById(id);
  function add(parent, tag, text, id) {
    const node = document.createElement(tag);
    if (text) node.textContent = text;
    if (id) node.id = id;
    parent.append(node);
    return node;
  }

  const details = add(document.querySelector(".prompt"), "details", "", "steps");
  function refresh() {
    // practice.js has already selected the app and resolved any invalid fragment.
    details.open = false;
    details.replaceChildren();
    const id = byId("picker").value;
    const mode = byId("change").getAttribute("aria-pressed") === "true" ? "change" : "first";
    const item = craftExercises.find(item => item.id === id);
    const lines = guides[id]?.[mode];
    const prompt = byId("request").textContent;
    details.hidden = !lines || item?.[mode].prompt !== prompt;
    if (details.hidden) return;

    const [intro, calls, ending] = lines.join("\n").split("\n\n");
    const actions = calls.split("\n");
    add(details, "summary", "Tool steps for the compact Linux launcher · " + actions.length + " calls");
    const note = add(details, "p");
    note.append("In your new project folder, run ");
    add(note, "code", byId("command").textContent);
    note.append(". Check the linked window before you paste. If you use the signed desktop release, choose Copy request above.");
    const controls = add(details, "div");
    controls.className = "row";
    const button = add(controls, "button", "Copy request with steps", "copy-steps");
    button.type = "button";
    const status = add(controls, "span", "", "steps-status");
    status.setAttribute("role", "status");
    const request = prompt + "\n\n" + lines.join("\n");
    button.addEventListener("click", async () => {
      button.disabled = true;
      status.textContent = "";
      byId("steps-selection")?.remove();
      try {
        await navigator.clipboard.writeText(request);
        if (status.isConnected) status.textContent = "Copied the request and all steps.";
      } catch {
        // A delayed denial may belong to the previous exercise.
        if (!status.isConnected || !details.open) return;
        const area = add(controls, "textarea", "", "steps-selection");
        area.setAttribute("aria-label", "Request with tool steps");
        area.rows = 5;
        area.readOnly = true;
        area.value = request;
        area.focus();
        area.select();
        status.textContent = "Selected the request and steps. Use Copy or press Ctrl+C.";
      } finally {
        button.disabled = false;
      }
    });

    for (const line of intro.split("\n")) add(details, "p", line).className = "note";
    const list = add(details, "ol", "", "tool-calls");
    for (const action of actions) {
      const call = action.slice(action.indexOf(". ") + 2);
      const space = call.indexOf(" ");
      const row = add(list, "li");
      add(row, "strong", call.slice(0, space));
      add(row, "br");
      // Allow narrow windows to wrap at JSON punctuation. Keep the exact text
      // intact for people copying a single call from the page.
      const args = add(row, "code");
      for (const part of call.slice(space + 1).split(/([,:])/)) {
        args.append(part);
        if (part === "," || part === ":") add(args, "wbr");
      }
    }
    add(details, "p", ending, "steps-finish");
  }

  window.addEventListener("hashchange", refresh);
  refresh();
})();
