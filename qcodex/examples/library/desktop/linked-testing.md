# Check the desktop practice requests

[Read the live KSU results](practice/validation.md) for the 17 editors. The compact Linux viewer offers two choices. **Copy request** takes the same short text as the [portable pack](practice). **Copy request with steps** adds a reviewed sequence of tool calls. Read the steps before pasting. They assume a fresh project folder and a linked editor with the matching menu.

A valid file and a correct answer are separate checks. For example, an early LightCraft run exported the right image but the client passed only its dimensions to the service. The current exercise asks for the size and location of the colored shape. The two previews matched the saved pixels and the model found the shape in both. For the full design, open the file in the editor.

## Check a Linux build

From this directory, use Python 3.11 or later. Build the manager as described under [packaging and verification](README.md#packaging-and-verification). The browser tests need Playwright and Chromium. The file checks run offline.

```sh
python3 -B check_practice.py
python3 -B -m unittest test_guides
python3 -B check_saved_files.py
```

The browser check also accepts `--browser /path/to/chromium`. It tries both requests in each editor, swaps the choices, then tests 12 animation and paint cases. The 44 exercise assets are unchanged. Each app’s source revision is in [catalog.js](practice/catalog.js).

### Match the tested client

The trial used the compact Python launcher with the [linked examples](linked/README.md) already applied. Its `craft_mcp.py` started at SHA-256 `f7de42c3e6840ce11ce2dec3d215b89cdb8a954643dee7a5a13eec034ae19b6e`. Set `stage` to a trusted disposable copy of that launcher, including its helpers, recipes and the prepared desktop files. Leave the installed launcher untouched during this check.

```sh
set -eu
here="$PWD/linked"
(
    cd "${stage:?Set stage to the staged launcher directory}"
    for patch in open-parameters light-previews
    do
        git apply --check "$here/$patch.patch"
        git apply "$here/$patch.patch"
    done
)
python3 -B linked/check_parameters.py "$stage"
python3 -B linked/check_previews.py "$stage"
sha256sum "$stage/craft_mcp.py"
```

The tested result has SHA-256 `04987e51e337eba93e8559a760f698c583346c1620142d810c34ab276e387d83`. The fixtures check six argument menus and twelve preview menus. Neither check starts an editor or uses an account.

- **Open parameters.** Some calls accept an object with arbitrary nested fields. The adapter makes that permission explicit in their input schemas. Closed objects and named fields retain their constraints. It sends the actual arguments through unchanged.
- **LightCraft previews.** QCodex 0.179.0 preferred a structured result over the picture and text returned with it. The compatibility patch keeps the image and one copy of the summary in the content list. For the four image tools it omits the promise of a structured result. Other tools and error replies stay unchanged. Check a newer client’s native mixed-output support before including this patch.

### Try an exercise

Open `qcodex-examples --practice`, select an editor and read the request. Copy any listed input into a new project folder. Start the indicated launcher there. Paste one request, check the steps and inspect the open editor before going on. Using a hosted model may consume account credit.

For each saved file, start a fresh editor process, reopen the file and verify what changed. Repeat with the second request in a different folder. Compare the two outputs in the offline checker. The steps and starter guide are separate. Copying a request does not update your saved guide or any other account.
