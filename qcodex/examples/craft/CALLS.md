# Five worked tool sequences

These are ordered MCP calls from the [launcher menu](recipes.json). Each line gives the tool name followed by its JSON arguments. Substitute returned IDs and authorized folders. The input files are outputs of earlier examples. In your own files, inspect the current values before editing.

## Word — Change “water” to “maps” in the packing note

Replace a unique phrase in place. Check the surrounding paragraph before saving a copy.

```text
open_document {"path": "notes.docx"}
inspect_document {}
select_text {"text": "water"}
type_text {"text": "maps"}
inspect_document {}
save_document {"path": "packing.docx"}
```

The two paragraphs read “Field notes” and “Bring maps.” The title and punctuation survive.

## Deck — Shorten the second line on slide two

Repair a saved slide from the current file. Read the body ID and retain its first line. Check the cover separately.

```text
open_presentation {"path": "record.pptx"}
go_to_slide {"index": 1}
inspect_slide {"index": 1}
set_text {"id": 271, "text": "Check soil\nLog pH"}
inspect_slide {"index": 1}
go_to_slide {"index": 0}
inspect_slide {"index": 0}
save_presentation {"path": "repair.pptx"}
```

Use the body ID returned for the second slide. The saved file has two slides. Gardens remains on the cover. Planning contains Check soil and Log pH.

## Grid — Raise the paper rate to 15

Revise only the rate. Verify recalculated cost 30, total 45 and balance 5. Keep the formulas.

Match the returned workbook ID in `list_windows`. If the open result has
only an index, match that position and the title when given. Replace
`$doc` with the row's integer `doc`. Stop if the target is unclear.

```text
agent_folders {}
open_workbook {"path": "$read_folder/estimate.xlsx"}
list_windows {}
read_range {"doc": "$doc", "range": "A2:D4"}
set_cell {"doc": "$doc", "cell": "C3", "input": "15"}
get_cell {"doc": "$doc", "cell": "D3"}
get_cell {"doc": "$doc", "cell": "D5"}
get_cell {"doc": "$doc", "cell": "D7"}
save_workbook {"doc": "$doc", "path": "$write_folder/repriced.xlsx"}
```

D3, D5 and D7 still contain formulas. Their saved values are 30, 45 and 5.

## Pdf — Add a Vet field and enter Lee

Add a missing editable field in a verified blank rectangle. Reopen the saved copy and check its value.

```text
doc_open {"path": "$read_folder/filled.pdf"}
tool_call {"name": "form_fields", "arguments": {"doc": "$doc"}}
tool_call {"name": "form_add_field", "arguments": {"doc": "$doc", "page": 1, "type": "text", "name": "Vet", "rect": [75, 300, 205, 324]}}
tool_call {"name": "form_fill", "arguments": {"doc": "$doc", "values": {"Vet": "Lee"}}}
doc_save {"doc": "$doc", "path": "$write_folder/clinic.pdf"}
doc_open {"path": "$write_folder/clinic.pdf"}
tool_call {"name": "form_fields", "arguments": {"doc": "$doc"}}
```

Use the new document ID after reopening. Pet remains Milo, Age remains 4 and Vet reads Lee. The rectangle is specific to this fixture.

## Solid — Drill four through holes in a plate

40 by 30 plate, 5 thick. Hole centers are 5 mm from each edge. Check volume 5748.67 mm³.

```text
create_part {"length": 40, "width": 30, "thickness": 5, "holes": [{"x": 5, "y": 5, "diameter": 4}, {"x": 5, "y": 25, "diameter": 4}, {"x": 35, "y": 5, "diameter": 4}, {"x": 35, "y": 25, "diameter": 4}]}
measure {}
save {"path": "plate.sc"}
```

The measurement returns one closed body. Subtracting four cylinders from the stock gives 6000 − 80π cubic millimeters.
