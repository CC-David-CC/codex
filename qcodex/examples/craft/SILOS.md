# Additional local app silos

The optional PhotoCraft, NoteCraft and ProseCraft shortcuts use the existing
QCodex account and launch separate per-session MCP servers. Their definitions
are stored under `~/.local/share/qcodex/silos/`. The combined menu discovers
these definitions and presents the same tool schemas as each shortcut.

Register the relevant executable after building the app from its source. The
command below uses paths only as examples. For ProseCraft, provide Node 24 and
its compiled MCP `dist/index.js` together with its installed dependencies.

```sh
python3 install_silo.py photo /path/to/photocraft-cli
python3 install_silo.py note /path/to/notecraft-cli
python3 install_silo.py prose /path/to/node --entrypoint /path/to/mcp/dist/index.js --data /path/to/open-folder
qcodex --app photo,note
qcodex-all --apps prose,note --no-examples
qcodex-note --workspace /path/to/test-notebooks --approve-silo
```

`--data` selects the app workspace. Defaults are the app's folder under
`~/Documents/ArtCraft/Agents`. PhotoCraft uses a headless session with read and
write access limited to its workspace. NoteCraft uses the specified notebooks
folder. ProseCraft expects an existing open-folder sync directory. Creating an
empty folder does not create a ProseCraft project. `qcodex-photo`, `qcodex-note`
and `qcodex-prose` select the same respective silo as the combined launcher.
The installer refuses to overwrite a different shortcut or profile. QCodex's ordinary tool-approval settings apply to these three profiles. For one selected
silo, `--workspace` temporarily selects an existing directory and `--approve-silo`
preapproves that silo for the session. Use preapproval only with trusted data.

Examples are hints. `--no-examples` removes them without changing the tools or
underlying application. Read the current page before replacing it. NoteCraft's
native page write does not provide a revision precondition, so concurrent
changes between reading and writing can still be overwritten. ProseCraft's
scene writes accept `expectedRevision`, which rejects stale revisions.
PhotoCraft's headless session opens files as snapshots; reopen a saved file to
pick up a change made by another process.

A reasoning-off QCodex trial on synthetic data created, modified, saved and
reopened a PhotoCraft project in 14 calls. A second 14-call trial preserved a
layer added by a separate process and recovered from a missing file. NoteCraft
created and revised two pages in 12 calls. A second eight-call trial picked up a
separate edit and recovered from a missing page, after an unsuccessful attempt
to open a window in the headless session. ProseCraft modified a scene and
created a chapter in 12 calls. A second eight-call trial re-read another
writer's edit, used its new revision, preserved the edit, and recovered from a
missing scene. These are single observations on synthetic data. They do not
prove live simultaneous editing or general task reliability.

A separate QCodex app-server smoke test used each installed shortcut with its
synthetic workspace. Each model read the saved collaborator-edited artifact.
The NoteCraft, ProseCraft and PhotoCraft shortcuts exposed 10, 21 and 20 tools
respectively, and each menu matched its combined-menu entry.
