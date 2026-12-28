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

## Cross-app handoff

![Calls and time for each stage](cross_app.svg)

[Download stage metrics](cross_app.csv). The same local model used reasoning off and four compact MCP servers in one thread. Turn 1 read PDF S-38 and requested an editable spreadsheet. Turn 2 requested a Word decision memo using the verified figures. Turn 3 requested a two-slide Deck brief. Each trial had a separate working folder. The test measures shared context across tools. The model could use conversation history instead of reopening the spreadsheet.

The synthetic quote specified three venue days at $175 and twelve meals at $25, with a $950 ceiling. Correct results are $525, $300, $825 total and $125 remaining.

| Stage | First trial | Revised examples |
| --- | --- | --- |
| PDF to Grid | The first save reversed the two costs despite a correct total. A row-label hint fixed the calculations. One column header still read Item instead of Cost. | Correct line formulas, labels, total and balance without a hint. The model adapted the example to a different starting row. |
| Word | Correct reference, costs, balance and recommendation. | Correct figures. The model added an unsupported assurance that no further approval was needed. |
| Deck | Two slides with the right numbers but stale footers after deleting a cover. | Correct figures with an extra cover, three slides instead of two. The deck repeated the unsupported assurance. |

Total calls fell from 73 to 25, with different quality issues. The revised menu added a line-cost example and guidance on two slides without a cover. The first trial also received a hint during the spreadsheet turn. The sample cannot separate the effect of each change.

A separate two-turn review used copies of the revised files. It took 15 Word/PDF calls and 7 Deck calls outside the chart. With explicit instructions to use two content slides and no cover, the deck contained exactly two slides with the correct amounts and recommendation. The review replaced the original spending assurance with wording about additional sponsor approval. The quote never supplied approval rules. Treat these outputs as drafts requiring policy review.

## Simulated handoffs in open windows

![Simulated handoffs](handoffs.svg)

[Trial-level data](handoffs.csv) covers two model turns per trial with reasoning off. Two independent MCP clients shared an open desktop app on a private Ubuntu Xvfb display. Between turns the second client made an unsaved edit. The model had to discover the new value, use it in the next task and save a copy. We checked the saved result and the source. This tests sequential edits. Simultaneous typing and collaboration with a real person remain untested.

Word, Grid and Solid passed on the first trial. All five passed eventually. Each retry started fresh, with changes to setup or guidance. The final attempts received no extra tool hints.

* Deck first wrote to the cover despite reading Noel on Rollout. The next attempt used the right slide with the old owner. With the revised inspection example the model activated Rollout, used Noel and preserved the other slides. A separate adapter check rejects a known mismatch between the inspected and active slide for both text routes. It cannot prevent a concurrent change.
* PDF initially opened a separate document and missed the unsaved change. Using the visible window and a tool hint recovered Inez but omitted the task. Another attempt edited the field correctly and printed a save command without executing it. The final example showed the registered save route. The saved Action read “Inez to check dates” and retained the other fields.

The five additional [worked calls](../CALLS.md) came after these model trials. They have direct tool replay coverage. The charts do not measure their impact on model performance.

## Additional app silo trials

![Tool calls for three-turn app trials](silo_calls.svg)

[Download the per-trial counts](silo_calls.csv). Each row is one ephemeral
QCodex session with reasoning off. The takeover trials include a separate writer
between requests and intentionally missing targets to test recovery. The
NoteCraft takeover also attempted an unavailable desktop window. The model
recovered by reading the page directly. The saved artifacts were checked after
each trial. PhotoCraft opened the collaborator's saved copy, NoteCraft re-read
the changed Markdown page, and ProseCraft re-read the changed scene and supplied
its current revision. These checks do not prove safe simultaneous editing.

### Cross-app repeat

A fresh reasoning-off run used quote S-41 and explicitly requested two content
slides and no unsupported approval claims. PDF to Grid took 15 calls, the Word
memo took 7, and the Deck took 11. The workbook contained editable line-cost,
total and remaining-budget formulas with cached values of $640, $330, $970 and
$130. The saved Word file contained those figures. The saved presentation had
exactly two slides and used the same figures. Neither saved deliverable asserted
an approval rule. This was one new input with more explicit instructions than
the earlier benchmark. It does not establish a general pass rate.

Two additional fresh routine trials used the installed NoteCraft and
ProseCraft shortcuts with reasoning off. Each completed three requests in 11
tool calls with zero tool errors. Saved pages, scene text and the new chapter
were checked independently. These are individual observations, not a claim of
zero errors across every workflow.
