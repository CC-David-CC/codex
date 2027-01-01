# Choose desktop Craft apps for a QCodex session

Start with `qcodex-word` to work on a document or `qcodex-all --apps word,grid`
to work on a document and a spreadsheet together. Each shortcut starts your
existing Linux QCodex launcher with the selected native MCP servers. Your
account, chat history and model settings stay the same.

## Select apps from qcodex

After installing this example, use one command for one or more apps.

```bash
qcodex --app word
qcodex --app word,deck
qcodex --app word, deck
qcodex --app all
qcodex --app word,grid --no-examples
qcodex --app pdf --full-tools
```

The supported names are `word`, `grid`, `deck`, `pdf` and `solid`. Put
`--app` first, before model options or a prompt. Plain `qcodex` keeps its
existing configuration. The `qcodex-word` and other shortcuts continue to work.
The installer saves the original launcher as `~/.local/bin/qcodex-base` and
uses a small selector at `~/.local/bin/qcodex`. If `qcodex-base` is already in
use, the installer stops without replacing it.

To put the [desktop guide](DESKTOP-GUIDE.txt) on your desktop, run
`cp -n qcodex/examples/craft/DESKTOP-GUIDE.txt "$(xdg-user-dir DESKTOP)/QCodex Craft Apps.txt"`.

## Choose a command

The app links open the CC-David-CC forks at the revisions in
[sources.tsv](sources.tsv). The last column links to each app’s Linux notes.

| Command | Editors | Initial Craft tools | Linux notes |
| --- | --- | ---: | --- |
| `qcodex` | None in a clean profile | 0 | Existing settings |
| `qcodex-word` | [WordCraft](https://github.com/CC-David-CC/wordcraft/tree/ae74dc249cd313dd1699bd5ada171423672e31ba) | 12 | [ae74dc24](https://github.com/CC-David-CC/wordcraft/blob/ae74dc249cd313dd1699bd5ada171423672e31ba/docs/browser-qcodex-179.md#linux-desktop-with-qcodex) |
| `qcodex-pdf` | [PdfCraft](https://github.com/CC-David-CC/pdfcraft/tree/38b95465a85d45eb5315a590a037b7285b456bc3) | 25 | [38b95465](https://github.com/CC-David-CC/pdfcraft/blob/38b95465a85d45eb5315a590a037b7285b456bc3/docs/browser-qcodex-179.md#linux-desktop-with-qcodex) |
| `qcodex-solid` | [SolidCraft](https://github.com/CC-David-CC/solidcraft/tree/e4bb9249a6b49630f7491d412f2cce8ac7c6d2e7) | 15 | [e4bb9249](https://github.com/CC-David-CC/solidcraft/blob/e4bb9249a6b49630f7491d412f2cce8ac7c6d2e7/docs/browser-qcodex-179.md#linux-desktop-with-qcodex) |
| `qcodex-grid` | [GridCraft](https://github.com/CC-David-CC/gridcraft/tree/eebd45f37a5f1157c5f694e6a85e1a879d9c5ae6) | 23 | [eebd45f3](https://github.com/CC-David-CC/gridcraft/blob/eebd45f37a5f1157c5f694e6a85e1a879d9c5ae6/docs/browser-qcodex-179.md#linux-desktop-with-qcodex) |
| `qcodex-deck` | [DeckCraft](https://github.com/CC-David-CC/deckcraft/tree/5eda7f847a8936351ecb46c493062439fc268ed0) | 13 | [5eda7f84](https://github.com/CC-David-CC/deckcraft/blob/5eda7f847a8936351ecb46c493062439fc268ed0/docs/browser-qcodex-179.md#linux-desktop-with-qcodex) |
| `qcodex-all` | All installed apps in this example | 88 with all five | [Tool comparison](https://github.com/CC-David-CC/WebOS/blob/96e000c61c255b8323c3f83fc1cea837672825ec/docs/browser-qcodex-tools.md#how-the-five-linux-tool-lists-compare) |

See the [workflow checks and reasoning charts](benchmarks/README.md) for measured results.

## Compare the same tools with and without examples

Each app owns its workflow examples. The combined menu is the union of the
selected app menus. Each example is attached to one relevant tool. There is
no fixed quota. Add an example when an error repeats and a replay shows a
better result. To try another workflow, add a tool name, a note and steps
under that app in `recipes.json` and check the output in `test_recipes.py`.
Opening a menu only displays the instructions. The model chooses which
operations to run. Start a fresh session for each comparison.

| Command | What the model sees |
| --- | --- |
| `qcodex-all` | 88 tools with all five apps, 35 workflow examples on desktop |
| `qcodex-all --no-examples` | The same tools and schemas without the added workflows |
| `qcodex-all --full-tools` | 326 native tools, bypassing the adapters |

The compact adapters stay active with `--no-examples`. For example, SolidCraft
translates `timeline="full"` to `timeline=true` in both compact modes. Use
`--full-tools` to test native input handling with the larger menu.

The same flags work on individual shortcuts. To evaluate a trained model, give
`qcodex-deck --no-examples` the same task as `qcodex-deck` and compare saved files.
Training can teach call patterns. The MCP server still executes the actions.

[recipes.json](recipes.json) supplies both the menu text and the replay tests.
See [five worked tool sequences](CALLS.md) for requests, arguments and saved output checks.

Use fresh paths in your app's agent folders. The examples use a returned numeric
`$doc` and authorized read and write directories for path placeholders.

| App | Tool with example | Workflow |
| --- | --- | --- |
| Word | `create_document`, `execute` | Write styled paragraphs or place a populated table after a title |
| Word | `type_text`, `inspect_document`, `list_commands` | Nest bullets in a numbered list, insert between paragraphs, add a header and numbered footer |
| Deck | `create_presentation`, `add_slide`, `run_command` | Make a cover and content slide, aligned columns or an editable chart |
| Deck | `go_to_slide`, `agent_folders` | Duplicate and reorder slides or place a PNG beside text |
| Deck | `inspect_slide` | Continue a teammate’s edit using the latest text on the requested slide |
| Deck | `set_text` | Activate the slide, inspect its shape IDs and revise just one text box |
| Deck | `add_slide` | Append a title and body or create two content slides without a cover |
| Grid | `write_range`, `new_workbook`, `set_cell` | Check totals, cross-sheet formulas and exact lookups |
| Grid | `write_range` | Turn a quote into line costs, total and remaining budget using formulas aligned to the item rows |
| Grid | `execute_command`, `open_workbook` | Apply dynamic conditional formatting or insert a row inside a SUM range |
| PDF | `tool_call`, `tool_search` | Extract a page or fill existing editable fields |
| PDF | `doc_inspect`, `edit_undo` | Edit an open form, undo a single incorrect entry and verify the saved values |
| PDF | `ui_open` | Continue a form in the visible window and save a copy from its document ID |
| Solid | `create_part` | Drill a spacer, measure and save SC |
| Solid | `open` | Inspect and edit the original height with timeline.edit, then save a copy |
| Solid | `inspect_design` | Inspect with {}. In an empty design join upright to base. Subtract base thickness from total height. |
| Solid | `batch` | Finish the sketch before extruding the closed profile. |
| Solid | `batch` | Fillet and chamfer by midpoint [x,y,z]. Edge indices change after each cut. Never reuse pre-cut indices. Front is y=0. |

The recipes use sample filenames. Select the actual input from the agent read
folder and save a new file in the write folder. Reordering starts with the
two-slide garden deck. Row insertion starts with the budget workbook.
The form example assumes editable Pet and Age fields.

Deck shape IDs can repeat across slides. Activate the target before editing.
For `set_text` and `text.set`, the compact adapter checks the active slide
against the last inspected, activated or added slide when known. A mismatch
returns an error before the edit. This preflight is separate from the write,
so a concurrent change can still occur. The check stays on with `--no-examples`.

For PDF collaboration use `ui_open` to load a file in the window. When a
teammate already has it open, use `doc_inspect` to find its ID. The desktop
example assumes an Action field and a current assignee named Sam. Use
`doc_save_copy` through `tool_call` to save a separate file.

Word uses new paragraphs for newlines unless `paragraphs=false`. Use
`format_paragraphs` for indexed edits. Deck supports 24 content slides with
one to five points each. Choose ocean, plum or ink. Solid checks closure,
dimensions and volume for rectangular or round stock with through holes.
Grid retains its native tools. PDF retains compact discovery via `tool_search`
and `tool_call`. Tool counts depend on the installed versions.

## Install on Linux

Use a graphical Linux session, Python 3.11 or newer and
[QCodex 0.179.0](../../../README.md#build-qcodex-in-ubuntu) at `~/.local/bin/qcodex`.
Run the shell examples from the root of the `qcodex/craft-menu-examples` checkout.

Each app needs its desktop executable and its matching CLI side by side, for
example `wordcraft` and `wordcraft-cli`. Use builds you trust. The installer
records their absolute paths. Keep the binaries there after installation.

### If you already have desktop builds

Pass one or more directories containing complete pairs. A single app is fine.
Replace the directory below with your own build output.

```bash
example=qcodex/examples/craft
python3 "$example/install.py" --dry-run "$HOME/craft-bin"
python3 "$example/install.py" "$HOME/craft-bin"
qcodex-all mcp list
```

The default follows QCodex’s approval settings. To preapprove the selected
editors’ tools, use `python3 "$example/install.py" --approve "$HOME/craft-bin"`
for the install step. This grants access to editing operations in connected
windows. Only use it with trusted editors and files. Shell approvals remain separate.

If you have already registered an app globally, inspect it first with a command
such as `qcodex mcp get wordcraft`. To switch from that global registration to a
shortcut, save any custom settings and run `qcodex mcp remove wordcraft`. The
installer leaves your global settings alone and reports any conflict.

### If you need the desktop builds

The following Bash example fetches the pinned sources from the five forks and
builds both binaries for each app. Use Rustup and the Linux build prerequisites
in the linked repositories. Check the app’s Rust toolchain and desktop library
requirements, including font and graphics support. Building all five needs
substantial disk space. Set `only=WordCraft` in the block to try one app first.

```bash
(
  set -eu
  example="$PWD/qcodex/examples/craft"
  root="$HOME/craft-desktop"
  only=""
  mkdir "$root"
  outputs=()
  while read -r name commit remote; do
    if [[ -n "$only" && "$only" != "$name" ]]; then continue; fi
    app="${name,,}"
    src="$root/$app"
    git init -q "$src"
    git -C "$src" fetch --depth=1 --no-tags "$remote" "$commit"
    git -C "$src" checkout --detach FETCH_HEAD
    test "$(git -C "$src" rev-parse HEAD)" = "$commit"
    (
      cd "$src"
      cargo build --locked --release --target-dir target -p "$app" -p "$app-cli"
    )
    outputs+=("$src/target/release")
  done < "$example/sources.tsv"
  python3 "$example/install.py" "${outputs[@]}"
)
```

The example creates a fresh `~/craft-desktop` directory. Choose another path
if it already exists. [install.py](install.py) checks each pair and creates
the shortcuts in `~/.local/bin`. Each points to the installed copy of
[launch.py](launch.py). The launcher passes per-process MCP settings to QCodex.
It never needs a copy of your WebOS key.

## Try it

```bash
qcodex-all --apps word,grid
```

Type `/mcp` to see the connections or `/mcp verbose` to see individual tools.
A request to the model can cost WebOS credits. Try a few examples with copies
of your files in `~/Documents/ArtCraft/Agents/<AppName>/`.

| Command | Example request |
| --- | --- |
| `qcodex-word` | Create a Team Update with a bold heading and two plain paragraphs. Save Monday.docx in the WordCraft agent folder and leave it open. |
| `qcodex-grid` | Open Invoice.xlsx, set B2 to 5, check the recalculated total and save a new copy as Five.xlsx. |
| `qcodex-deck` | Open Monday.pptx. Change only slide two’s speaker notes to “Three orders await pickup”. Save Tuesday.pptx. |
| `qcodex-pdf` | Open Orchard.pdf in the visible window. Rotate page two clockwise by 90 degrees and save a copy as Rotated.pdf. |
| `qcodex-solid` | Open Plate.sc. Change the 80 × 50 mm plate’s extrusion from 8 mm to 10 mm and save Thicker.sc. Verify the volume is 40,000 cubic millimetres. |
| `qcodex-all --apps word,grid` | Read totals from Invoice.xlsx in the GridCraft folder and save a summary in the WordCraft folder as Summary.docx. |

Use comma-separated names without spaces. Put `--apps` and `--full-tools` before
the prompt or subcommand, for example `qcodex-all --apps word,deck --thinking low resume`.
Two terminals can select different tools. Terminals attached to the same open
editor can see the same document.

## How the connections work

Each app runs its own `<app>-cli mcp --when-closed launch` process. QCodex
discovers names such as `mcp__gridcraft__read_range` from the native server.
The local bridge filters tools and adds editing operations for Word, Deck and Solid. Browser QCodex uses
[WebOS adapters](https://github.com/CC-David-CC/WebOS/blob/96e000c61c255b8323c3f83fc1cea837672825ec/docs/QCODEX-EDITOR-RELEASES.md).
These shortcuts affect Linux only.

## Agent folders

The installer creates one folder per app under `~/Documents/ArtCraft/Agents/`.
The folder names are `WordCraft`, `DeckCraft`, `GridCraft`, `PdfCraft` and
`SolidCraft`. Use the app's authorized read folder for inputs and write folder
for outputs. Expand paths to absolute paths before passing them to MCP.
The recipe placeholders `$read_folder`, `$write_folder` and `$doc` stand for
actual paths and the returned numeric document ID.

- WordCraft and PdfCraft receive explicit read and write folders. The headless
  PdfCraft server may omit `agent_folders`. In that case use the configured
  automation roots from the launch profile.
- GridCraft and DeckCraft use the visible editor’s agent folders. Passing
  automation roots to these CLI builds would start a headless session.
  In GridCraft, keep the returned `doc` across edits, reads and saves. If
  the app returns only a list position, match that index and the title
  when given in `list_windows`. Use the matching row’s integer `doc` for
  `$doc`. The index can refer to another workbook when used as an ID.
  Stop if the target is unclear.
- SolidCraft receives a required folder grant. Give it the full path to the
  file in `~/Documents/ArtCraft/Agents/SolidCraft` if needed.

Each editor has a separate registry and settings directory. Editor file
permissions do not restrict other QCodex tools.

## Check or upgrade the example

With all five apps installed, run `python3 qcodex/examples/craft/test_recipes.py`
to compare the two menus and replay the 34 headless workflows in temporary
folders. The visible PDF example requires a separate desktop session with
an open editable form. The test converts the sample presentation into the PDF input. It
uses the installed profiles.json by default or a path supplied on the command
line. It does not contact the model. For additional editor checks, pass the
corresponding CLI executable path to each `test_*_compact.py` script.

Run `python3 qcodex/examples/craft/test_craft.py` for offline tests with temporary
executables, no personal settings and no model calls. The tests cover all 31
nonempty app selections, normal launcher arguments, PDF menus and install conflicts.

You can run the same installer again to restore a missing link. To upgrade or
remove the example, first close sessions using these shortcuts. To remove the
selector, restore `qcodex` from `qcodex-base` before removing the example files. Inspect their
targets with `ls -l ~/.local/bin/qcodex-*`. Remove only the links that point to
`${XDG_DATA_HOME:-$HOME/.local/share}/qcodex/craft-example/launch.py`, then move
that `craft-example` directory aside to keep a backup of its settings. Reinstall
with the desired binary directories and options. Your original `qcodex` launcher,
normal profile, documents and binaries stay in place.
