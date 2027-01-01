# Finish a linked example in the editor

A saved file can reopen correctly while the person still sees Home, a cover slide, or an empty frame. These seven optional notes help QCodex check what is visible at the end of an example. They belong to the Linux Python launcher. They add text to tool descriptions and issue no commands on their own.

| Example | What to check before handing back the editor |
| --- | --- |
| CADCraft · Plan | Inspect the active drawing, fit the plate and leave a margin around its outline and hole. |
| DeckCraft · Gardens | Inspect and render slide 2. The agent and the person can be on different slides. Preserve the person's selection. |
| EffectCraft · Welcome | On the stopped composition with no dialog, hide Home if needed. Show the title at 1.5 seconds, frame 36 in this sample. Confirm the same composition and time. |
| FigCraft · Card | Fit the entire frame. Verify the reopened file still has no unsaved changes. |
| LightCraft · Proof | Preview the reimported photo using its returned ID. If the tour is visible, tell the person where to choose Next or Skip. |
| MaterialCraft · Tide | Close Home only after checking the package and ruling out unsaved work, a drag or a dialog. Preserve the startup preference. |
| PDFCraft · Report Notes | Check the saved text and the visible copy separately. Wait for a pending open and check the active path and page count. |

Use the values above for these exercises. In a different project, verify the active document, use the person's requested view and leave unrelated work alone. Each note depends on an exact recipe match and all required tools. A locally changed recipe keeps its own instructions. There is no change to headless, project-only, example-free or full menus.

## Check a staged launcher

Use a trusted, disposable copy of the matching [desktop launcher](../README.md#packaging-and-verification), including its `craft_mcp.py` and `recipes.json`. Set `stage` to the absolute path of the copy. From this directory, use Python 3.11 or later.

```sh
set -eu
here="$PWD"
(
    cd "${stage:?Set stage to the trusted launcher copy}"
    git apply --check "$here/linked-examples.patch"
    git apply "$here/linked-examples.patch"
)
install -m 0644 linked_examples.py "$stage/"
python3 -B check_linked.py "$stage"
```

The offline check runs the staged menu function with sample tool lists. It checks all seven recipes, repeated discovery, changed recipes and missing tools. Ship the patched adapter and helper together. To omit the feature, keep the original adapter.

[Recorded checks](checks.json) cover the installed Ubuntu editor versions, tool discovery, isolated first requests, edits, saves and fresh readbacks. The client received a synthetic reply in the request tests. The editor tests called real tools through QCodex using scripted inputs. These checks measure the available instructions and tool behavior. They do not measure how often a model follows a hint or certify the signed desktop builds or WebOS.
