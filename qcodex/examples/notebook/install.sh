#!/usr/bin/env bash
# Scope changes to a dedicated notebook runtime and one per-user shortcut.
set -euo pipefail
cd "$(dirname "$0")"
root="$HOME/.local/share/qcodex/notebook"
bin="$HOME/.local/bin"
pin=$(cat source-pin)
[[ "$pin" =~ ^[0-9a-f]{40}$ ]]
source_dir="$root/sources/$pin"
test -x "$bin/qcodex" || { echo 'Install QCodex first.' >&2; exit 1; }
mkdir -p "$root/sources" "$bin"
if [[ ! -e "$source_dir" ]]; then
    git init -q "$source_dir"
    git -C "$source_dir" fetch --depth 1 https://github.com/CC-David-CC/notebook.git "$pin"
    git -C "$source_dir" checkout --detach FETCH_HEAD
fi
test "$(git -C "$source_dir" rev-parse HEAD)" = "$pin"
if [[ ! -x "$root/.venv/bin/python" ]]; then
    uv venv --seed --python 3.12 "$root/.venv"
fi
source "$root/.venv/bin/activate"
uv pip install playwright==1.56.0 nbformat==5.10.4 -r "$source_dir/requirements-build.txt"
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
if [[ ! -f "$source_dir/node_modules/jupyterlite/lab/index.html" ]]; then
    python "$source_dir/prepare.py"
fi
python test_notebook.py
dest=$(mktemp -d "$root/adapter.XXXXXXXX")
install -m 644 notebook.py bridge.js source-pin "$dest/"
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
