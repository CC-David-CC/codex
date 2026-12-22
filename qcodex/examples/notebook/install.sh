#!/usr/bin/env bash
# Scope changes to a dedicated notebook runtime and one per-user shortcut.
set -euo pipefail
cd "$(dirname "$0")"
root="$HOME/.local/share/qcodex/notebook"
bin="$HOME/.local/bin"
pin=b77958f9abbeabd01d44ae651f87e249878412cc
test -x "$bin/qcodex" || { echo 'Install QCodex first.' >&2; exit 1; }
mkdir -p "$root" "$bin"
if [[ ! -e "$root/source" ]]; then
    git init -q "$root/source"
    git -C "$root/source" fetch --depth 1 https://github.com/CC-David-CC/notebook.git "$pin"
    git -C "$root/source" checkout --detach FETCH_HEAD
fi
test "$(git -C "$root/source" rev-parse HEAD)" = "$pin"
if [[ ! -x "$root/.venv/bin/python" ]]; then
    uv venv --seed --python 3.12 "$root/.venv"
fi
source "$root/.venv/bin/activate"
uv pip install playwright==1.56.0 nbformat==5.10.4 -r "$root/source/requirements-build.txt"
if ! python - <<'CHECK'
from pathlib import Path
from playwright.sync_api import sync_playwright
with sync_playwright() as pw:
    if not Path(pw.chromium.executable_path).is_file():
        raise SystemExit(1)
    pw.chromium.launch(chromium_sandbox=True).close()
CHECK
then
    PLAYWRIGHT_SKIP_BROWSER_GC=1 python -m playwright install chromium
fi
if [[ ! -f "$root/source/node_modules/jupyterlite/lab/index.html" ]]; then
    python "$root/source/prepare.py"
fi
python test_notebook.py
dest=$(mktemp -d "$root/adapter.XXXXXXXX")
install -m 644 notebook.py bridge.js "$dest/"
install -m 755 launch.py "$dest/"
link="$bin/qcodex-notebook"
if [[ -e "$link" || -L "$link" ]]; then
    case "$(readlink "$link" || true)" in
        "$root"/adapter.*/launch.py|"$PWD/launch.py") ;;
        *) echo "Existing launcher at $link is unrelated" >&2; exit 1 ;;
    esac
fi
ln -sfnT "$dest/launch.py" "$link"
"$link" mcp list
