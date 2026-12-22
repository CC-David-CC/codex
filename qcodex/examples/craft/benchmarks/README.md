# QCodex Craft workflow checks

On the three-slide Deck task, **the corrected menu produced the right file at all four reasoning levels**. High was fastest in this sample at 23.15 seconds. With reasoning off, the corrected menu halved MCP calls from 18 to 9 and fixed the saved slide. These are single observations. Timing includes tool execution and may vary with caching and server load.

## Turns and actions

![Actions within each user turn](turns.svg)

A user turn starts with one request and ends when the model finishes. All eight trials used one user turn. Each square marks one action. Tool rounds count groups of action starts between app-server token usage updates. They estimate how often the model went back to tools. Some rounds contain several actions. On the original menu low also issued two shell directory checks despite the MCP-only instruction. Those checks count as actions and are excluded from MCP call totals.

## Reasoning level and slide targeting

![Reasoning levels compared](reasoning.svg)

[Download the observed calls, actions, elapsed seconds and results](reasoning.csv). The CSV uses zero-based slide indices. The charts use human slide numbers.

The local QCodex app server ran qwen4-llm-49-gpu in a fresh thread for each trial. The test opened a three-slide PPTX. The first slide gave the approved market, target and owner. The second had two missing values and the third held an archive record. The first two slides reused shape ID 3. The model was asked to fill the two missing entries from the approved brief and preserve the rest. Checks reopened the PPTX and compared the text and order of all three slides. A corrected targeting mistake counts as a pass if the saved result is right.

The original compact menu was at b0940325. The revised menu includes explicit slide activation, a targeted edit and an append example, plus short tool guidance. The comparison measures these changes together. It does not establish that any one change caused the difference.

## Earlier single-task checks

![Saved files across 22 workflows](workflows.svg)

[Download the 22 paired results](workflows.csv). These earlier reasoning-off tests compare six initial examples at c13729a8 with selected later development runs. Existing passes without another trial carry forward. Some experimental examples were later removed. This is a development sample, not a reliability estimate for the final menu. The file checks cover document structure, slide layout, spreadsheet formulas, PDF fields and annotations, and measured solid geometry. The PDF redaction check used synthetic text.

Regenerate the charts with `python3 charts.py` from this folder. Only the Python standard library is required.

## Five turns with an existing file

![Five-turn saved file checks](continuity.svg)

[Download each checkpoint and tool count](continuity.csv). Each row is a fresh ephemeral QCodex app-server thread with reasoning off. Each thread uses its own working directory and saves a separate file at each turn. The five prompts ask the model to finish an incomplete file, revise one value, make a temporary change, correct it and add a professional finishing touch. The model sees the prior conversation. It can retry tools and still pass the file check.

| App | What the checks cover |
| --- | --- |
| Word | Fill two missing plan entries from a brief. Revise only the plan lead, restore the budget and add an action for the new lead. Keep headings, the approved text and italic reference. |
| Deck | Complete a rollout slide from the brief, change its owner, restore the correct target and append a closing slide after the archive. |
| Grid | Extend a formula, change a quantity, restore the approved price and recommend a purchasing action. Keep the formulas and the source sheet. |
| PDF | Fill a dispatch form, revise the owner, restore the printed limit and assign the new owner an action. Preserve editable fields and printed text. |
| Solid | Add the missing fourth hole, change thickness, restore width from hole spacing and rename the holes. Check saved features, closure and volume. |

A miss on an early turn can carry into later checks. The temporary change is intentional. Recovery is prompted and can use an inverse edit instead of an undo command. The finish task tests a short contribution. It does not establish that a long professional project can be completed autonomously.

The first Deck trial edited the active slide while the target was on a different slide. Explicit activation fixed that issue. The second trial inserted a closing slide before the archive and lost its body text. The latest example first activates the final slide and uses a layout with a body placeholder. The initial PDF trial emitted text resembling tool calls on three turns. No corresponding save occurred. Missing files count as misses even when the model reports completion.

The PDF retry used the registered tool_call route and saved every version. Undo was unavailable after reopening the file. The model restored just the incorrect field and kept the revised owner. For the last turn the form names Nia as owner and the action reads “Review dispatch plan and confirm owner assignment.” The initial validator required the action to repeat Nia's name. We relaxed that extra requirement after inspection because the prompt asked for an action for the current owner. Under the name-repetition check the score would be 24 of 25 instead of 25 of 25.

The latest results span development versions. Each of the five scenarios was run as a sequence, so 25 saved checkpoints do not represent 25 independent tests. The reasoning-level comparison used the seven-example Deck menu before the later two-content-slide example was added.
