# Desktop practice results

**January 1, 2027** · Ubuntu 26.04, X11, QCodex 0.179.0 and the compact Linux launcher. Each editor had a fresh project folder and synthetic inputs. The model trials used the live KSU service with `qwen4-llm-49-gpu`. The [exercise list](README.md) has the short requests and reference files.

| Test | What we asked for | Verified results |
| --- | --- | --- |
| Direct editor checks | Both exercises in every app, driven by a test program | 34 of 34 across 40 files |
| QCodex with tool steps | Both requests with the numbered calls added | 34 of 34 across 40 files |
| QCodex with the short request | Only the changed request in each app, with the usual starter guide | 17 of 17 across 20 files after correcting two guides |

These counts combine matching tests from several runs. We repeated the affected exercises when the guide, request or preview handling changed. Each case is one observed outcome. Results can vary on a new run. The signed desktop clients and WebOS use their own menus and need separate tests.

## What happened in the editor

**Direct checks.** A test program made 319 calls in linked editors and 94 in new processes. It checked the saved content, including paragraph styles, spreadsheet formulas, graph connections, exported pixels and solid volumes. The four input copies were unchanged. One TextureCraft window took longer than the initial close timeout. A software-rendered repeat closed in 11.18 seconds and the saved project passed a fresh render check.

**Guided requests.** The first pass saved the requested work in all 34 cases. One PDF call used a quoted number and needed a retry. A MaterialCraft run skipped a separate check of the active graph. We clarified those steps and the initial document check in FigCraft. PhotoCraft and LightCraft now include previews of the saved image. We also repeated both exercises in DesignCraft and TextureCraft with the revised starter guides.

In the final set, all 276 editor calls succeeded in order. Another 94 calls checked the saved work in fresh sessions. All 20 requested previews reached the service. In five exercises the model wrote equivalent arguments differently, such as naming a default style. We checked the actual files and tool results independently of the assistant’s description.

**Short requests.** The original pass got 15 of 17 right. DesignCraft made the subtitle 60 pt instead of 26 pt. TextureCraft painted above the center of the sphere. Both passed after we clarified text selection and viewport coordinates. We also repeated LightCraft after fixing preview delivery. The other 14 results are unchanged.

Across those 17 outcomes, six included a rejected tool call followed by recovery. DeckCraft, DesignCraft and VectorCraft tried to inspect an empty editor. FigCraft and PhotoCraft sent unsupported fields. TextureCraft tried a headless render in an open window. We counted 157 editor calls and checked the files with 47 fresh calls plus two more on MaterialCraft. The material reused an existing color node, and AniCraft moved a graphic symbol containing the circle. Both met the requests.

## What to check yourself

The offline page reads selected properties. It cannot see your editor, confirm every intermediate step or certify a manufacturing design. Reopen the saved file and compare it with the request. For example, check the title and subtitle separately, render the sphere and inspect the last animation frame. A different project structure may need manual review.

The updated page accepted the 51 matching live results, flagged both original failures and caught all 53 file sets when tested against the other exercise. The TextureCraft check estimates the recorded stroke’s position on the built-in sphere in its default view. The visible result still depends on the brush and layers. AniCraft can use a direct shape or a simple graphic with a fill and optional outline.

[Open practice](index.html) · [Browse the requests](README.md) · [Check file hashes](SHA256SUMS)
