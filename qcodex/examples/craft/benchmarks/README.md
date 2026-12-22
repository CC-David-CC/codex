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
