# Desktop practice checks

We used the Linux Python Craft launcher with QCodex 0.179.0 on Ubuntu 26.04 in separate X11 sessions. All examples use synthetic files. These results describe the tested editor builds. They do not certify the Windows or signed installer menus, WebOS, or another model.

## Direct editing

Scripted MCP clients completed all 34 requests. They made 319 calls in linked editors and 94 more in new processes. All 40 saved files retained their hashes after reopening. We checked the saved content, including styles, formula results, text box identities, graph connections, image pixels and measured volumes. The four input copies kept their original hashes. The changed TextureCraft exercise passed the file checks but exceeded the short window close timeout. In a separate software-rendered repeat, a single close request took 11.18 seconds and the project passed a fresh render check.

The offline checker reads specific fields from the sample formats. Some editors serialize another valid solution differently. A report that asks for review means to open the file and compare it with the request. A match cannot establish that every action occurred. For example, SolidCraft records editable features in the saved files. The editor test separately measured the solids and exercised undo and redo.

## Local model runs

Each row contains one attempt per app. We used MiniCPM5-2B-Q4_K_M on a local RTX 3070 with temperature 0, seed 3667, a 32,768-token context and reasoning off. The harness supplied a worked example followed by the current request. The model picked tools and arguments from the QCodex menus. It received text results. Rendered images were captured separately. The example and tool schema were identical across the two requests in each pair.

The first pair used the installed example menus. The second used revised examples and a private experiment with eight tools each for DeckCraft and EffectCraft and extra slide information in DeckCraft. Other menus were unchanged. These were test conditions, and the outcome of a single request is not a reliability estimate.

| Setup | Request | Saved the requested files | Passed file checks | Finished with required steps | Also closed in time |
| --- | --- | ---: | ---: | ---: | ---: |
| Installed menus | First try | 17/17 | 16/17 | 15/17 | 13/17 |
| Installed menus | Change it | 17/17 | 12/17 | 11/17 | 9/17 |
| Private trial | First try | 15/17 | 15/17 | 13/17 | 13/17 |
| Private trial | Change it | 15/17 | 12/17 | 12/17 | 12/17 |

A file pass required a fresh reopen and a content check. A finished run also needed the tracked actions, a final reply and no unexpected files. The final column adds the window close check. We did not grade the wording of the replies. A missed close deadline alone does not identify a crash.

### What went wrong

* In the first pair, DeckCraft produced extra slides. Three changed requests in PhotoCraft, EffectCraft and SolidCraft produced the original example instead. The changed animation missed its target.
* In the private first try, DeckCraft and EffectCraft repeated calls without saving the requested files. AniCraft saved a correct file but skipped the requested render. SolidCraft saved the right plates, produced extra screenshots and never finished the reply.
* In the private changed requests, EffectCraft created two title layers. MaterialCraft left an extra graph and made Tide 512 × 256. SoundCraft kept the original first track name. SolidCraft repeated open calls without producing the files. FigCraft stopped on malformed tool arguments.

The offline checker agreed with independent checks on the 64 saved sets across these runs. It accepted 55 and flagged nine. Four runs produced no complete file set. It also accepted every direct reference, rejected every switched request and caught deliberate changes such as a correct total with a missing formula and a replaced slide number.

### Per-app file results

**Pass** means the files passed a fresh read and the independent content checks. **Review** means files existed and failed at least one check. **Missing** means no complete output set was available. The revision is the source used to build the tested executable. Full revisions are in [catalog.js](catalog.js).

| Editor | Version | Revision | Direct | First try | Change it | Private first | Private change |
| --- | --- | --- | --- | --- | --- | --- | --- |
| WordCraft | 0.22.0 | `639c30683dd0` | Both pass | Pass | Pass | Pass | Pass |
| GridCraft | 0.20.0 | `f74686e14782` | Both pass | Pass | Pass | Pass | Pass |
| DeckCraft | 0.20.0 | `435d00313e37` | Both pass | Review | Review | Missing | Pass |
| PDFCraft | 0.24.0 | `8cdd52d4c26a` | Both pass | Pass | Pass | Pass | Pass |
| PhotoCraft | 0.26.0 | `717f392bcf17` | Both pass | Pass | Review | Pass | Pass |
| VectorCraft | 0.25.3 | `be0def526d50` | Both pass | Pass | Pass | Pass | Pass |
| DesignCraft | 0.23.0 | `48f3a52d5836` | Both pass | Pass | Pass | Pass | Pass |
| FigCraft | 0.21.0 | `22fff2e46e63` | Both pass | Pass | Pass | Pass | Missing |
| CADCraft | 0.22.1 | `e9ea6fa9ae80` | Both pass | Pass | Pass | Pass | Pass |
| AniCraft | 0.4.0 | `48e80262c664` | Both pass | Pass | Review | Pass | Pass |
| FilmCraft | 0.21.1 | `540a6a9f4126` | Both pass | Pass | Pass | Pass | Pass |
| SoundCraft | 0.21.0 | `429490ceb3cc` | Both pass | Pass | Pass | Pass | Review |
| LightCraft | 0.24.0 | `0c514d28e510` | Both pass | Pass | Pass | Pass | Pass |
| EffectCraft | 0.27.1 | `ec63c4872f4a` | Both pass | Pass | Review | Missing | Review |
| TextureCraft | 0.7.4 | `97f7837e997f` | Both pass | Pass | Pass | Pass | Pass |
| MaterialCraft | 0.5.1 | `bcf8182fae5a` | Both pass | Pass | Pass | Pass | Review |
| SolidCraft | 0.79.0 | `2a5802b76a56` | Both pass | Pass | Review | Pass | Missing |
