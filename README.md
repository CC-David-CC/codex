# Qcodex 0.179.0 for WebOS

Qcodex is a terminal coding assistant. Start it in a project directory to ask questions, edit files, or run commands. The model runs at `https://api.ksu.codes/v1`. File and shell tools run on your machine.

The optional [Linux Craft example](qcodex/examples/craft/README.md) connects QCodex to WordCraft, GridCraft, DeckCraft, PdfCraft and SolidCraft. Select one editor with `qcodex-word`, pick a combination with `qcodex-all --apps word,grid`, or use `qcodex` with your normal settings.

## Choose a Qwen worker

Run `qcodex models` to see the available host and processor groups. A new installation defaults to `qwen4-llm-49-gpu`. Use the same model ID to start a terminal session or a thread on an app-server socket. Use a named CPU or GPU group in scripts. [Worker list and side-question commands](qcodex/README.md#run)

```bash
qcodex -m qwen4-llm-60-gpu -i screenshot.png -- "What does this screenshot show?"
```

## Install Qcodex

These steps build the interactive CLI on **Intel or AMD 64-bit PCs**.

- **Ubuntu Linux 24.04 or newer** — open Terminal and go to [Build Qcodex in Ubuntu](#build-qcodex-in-ubuntu).
- **Windows 11** — start with [Set up Ubuntu with WSL 2](#set-up-ubuntu-with-wsl-2).
- **Qcodex already installed** — [connect your WebOS account](#connect-your-webos-account).

### Set up Ubuntu with WSL 2

On a new Windows PC, open **PowerShell as Administrator** and run:

```powershell
wsl --install -d Ubuntu-26.04
```

Restart Windows if prompted. On first launch, Ubuntu asks you to create a Linux username and password. You will use that password for `sudo` during the build. [Microsoft’s WSL installation guide](https://learn.microsoft.com/en-us/windows/wsl/install)

From **PowerShell**, you can check the installation and open Ubuntu:

```powershell
wsl -l -v
wsl -d Ubuntu-26.04
```

Look for **2** in the `VERSION` column for Ubuntu. If you already have Ubuntu 24.04 or newer, use its name from that list in the launch command. If it shows version 1, follow [Microsoft’s WSL 2 conversion instructions](https://learn.microsoft.com/en-us/windows/wsl/install#upgrade-version-from-wsl-1-to-wsl-2).

Continue in the **Ubuntu terminal**. The commands below keep the build and demo project in your Linux home directory, which also improves build performance under WSL. [Working with files in WSL](https://learn.microsoft.com/en-us/windows/wsl/filesystems)

### Build Qcodex in Ubuntu

Use Bash in your Ubuntu terminal for the remaining steps. The build uses Python 3.11+ and downloads the Rust dependencies on its first run.

**1. Install the build tools.** Run this in Bash. If you already use Rust through `rustup`, skip the `sh.rustup.rs` line.

```bash
sudo apt update
sudo apt install git curl ca-certificates python3 build-essential cmake pkg-config libssl-dev libbz2-dev libcap-dev libasound2-dev
curl --proto '=https' --tlsv1.2 -sSf https://sh.rustup.rs | sh -s -- -y --profile minimal
. "$HOME/.cargo/env"
```

**2. Clone and build this branch.** Keep the checkout in place. The installed launcher reads its model settings from this directory.

```bash
git clone --depth 1 --branch webos/qcodex-179 https://github.com/CC-David-CC/codex.git "$HOME/qcodex-src"
cd "$HOME/qcodex-src"
data_dir="${XDG_DATA_HOME:-$HOME/.local/share}/qcodex"
CODEX_REPO_ROOT="$PWD" python3 scripts/build_codex_package.py \
  --target x86_64-unknown-linux-gnu --package-dir "$data_dir/runtime"
```

**3. Put `qcodex` on your PATH.** After the build succeeds, run these commands from the same checkout.

```bash
mkdir -p "$HOME/.local/bin"
ln -s "$PWD/qcodex/qcodex.py" "$HOME/.local/bin/qcodex"
export PATH="$HOME/.local/bin:$PATH"
```

If a new Ubuntu terminal says `qcodex: command not found`, add the `export PATH` line above to `~/.bashrc`. On Windows, reopen the same Ubuntu distribution whenever you want to use Qcodex.

## Connect your WebOS account

Use the key you received privately, or sign in to WebOS and open **System Tools → Account Management → API keys** to create one. [Open WebOS](https://ksu.codes/)

```bash
qcodex key
qcodex doctor
```

Paste the key at the hidden prompt and press **Enter**. The first command verifies and saves it. The second checks the installed CLI and checks the model catalog against the gateway. Both checks are free. For a first paid test, run `qcodex doctor --live -m llm-49-gpu` from a funded account. A successful test prints `qwen4-llm-49-gpu replied 'connected'`. To change keys later, run `qcodex key --replace`.

## Start your first session

Open a terminal in the folder you want to work on. To try Qcodex in a new folder, run:

```bash
mkdir -p "$HOME/qcodex-demo"
cd "$HOME/qcodex-demo"
qcodex -m qwen4-llm-49-gpu
```

At the **Qcodex prompt**, type `Create a README.md with the heading "My first Qcodex project".` and press **Enter**. Review any approval prompt it shows. Type `/quit` to return to your shell, then run `cat README.md` to see the result. A task that uses tools can make several billable requests.

| From your shell | What it does |
| --- | --- |
| `qcodex` | Start a chat using the saved default group |
| `qcodex -m llm-49-gpu --thinking high` | Start on the llm-49 GPU with high reasoning |
| `qcodex resume` | Reopen a previous session |

Inside a session, use `/workers` for placement and prices or `/model` for model settings. See the [Qcodex guide](qcodex/README.md) for screenshots, Plan mode, and context settings.

<details>
<summary>Test just the WebOS API before building the CLI</summary>

With Git and Python 3.10+ on Linux or macOS, clone the branch as shown above, then run these commands from its root. The first verifies your key for free. The second sends one metered request. Its charge depends on the serving worker and verified token counts. [Worker rates and measured speeds](https://github.com/CC-David-CC/WebOS/blob/webos/public-inference-api/deploy/INFERENCE-PRICING.md)

```sh
python3 qcodex/qcodex.py key
python3 qcodex/qcodex.py doctor --live -m llm-49-gpu
```

</details>

<details>
<summary>Original upstream OpenAI Codex README</summary>

<p align="center"><strong>Codex CLI</strong> is a coding agent from OpenAI that runs locally on your computer.
<p align="center">
  <img src="https://github.com/openai/codex/blob/main/.github/codex-cli-splash.png" alt="Codex CLI splash" width="80%" />
</p>
</br>
If you want Codex in your code editor (VS Code, Cursor, Windsurf), <a href="https://developers.openai.com/codex/ide">install in your IDE.</a>
</br>If you want the desktop app experience, run <code>codex app</code> or visit <a href="https://chatgpt.com/codex?app-landing-page=true">the Codex App page</a>.
</br>If you are looking for the <em>cloud-based agent</em> from OpenAI, <strong>Codex Web</strong>, go to <a href="https://chatgpt.com/codex">chatgpt.com/codex</a>.</p>

---

## Quickstart

### Installing and running Codex CLI

Run the following on Mac or Linux to install Codex CLI:

```shell
curl -fsSL https://chatgpt.com/codex/install.sh | sh
```

Run the following on Windows to install Codex CLI:

```shell
powershell -ExecutionPolicy ByPass -c "irm https://chatgpt.com/codex/install.ps1 | iex"
```

The standalone installers download from `https://releases.openai.com/codex` by default and fall back to GitHub Releases if a metadata or asset download is unavailable. To force GitHub Releases, set `CODEX_INSTALLER_USE_RELEASES_OPENAI_COM` to `false` (`0` and `no` are also accepted):

```shell
curl -fsSL https://chatgpt.com/codex/install.sh | CODEX_INSTALLER_USE_RELEASES_OPENAI_COM=false sh
```

```powershell
$env:CODEX_INSTALLER_USE_RELEASES_OPENAI_COM='false'; irm https://chatgpt.com/codex/install.ps1 | iex
```

Codex CLI can also be installed via the following package managers:

```shell
# Install using npm
npm install -g @openai/codex
```

```shell
# Install using Homebrew
brew install --cask codex
```

Then simply run `codex` to get started.

<details>
<summary>You can also go to the <a href="https://github.com/openai/codex/releases/latest">latest GitHub Release</a> and download the appropriate binary for your platform.</summary>

Each GitHub Release contains many executables, but in practice, you likely want one of these:

- macOS
  - Apple Silicon/arm64: `codex-aarch64-apple-darwin.tar.gz`
  - x86_64 (older Mac hardware): `codex-x86_64-apple-darwin.tar.gz`
- Linux
  - x86_64: `codex-x86_64-unknown-linux-musl.tar.gz`
  - arm64: `codex-aarch64-unknown-linux-musl.tar.gz`

Each archive contains a single entry with the platform baked into the name (e.g., `codex-x86_64-unknown-linux-musl`), so you likely want to rename it to `codex` after extracting it.

</details>

### Using Codex with your ChatGPT plan

Run `codex` and select **Sign in with ChatGPT**. We recommend signing into your ChatGPT account to use Codex as part of your Plus, Pro, Business, Edu, or Enterprise plan. [Learn more about what's included in your ChatGPT plan](https://help.openai.com/en/articles/11369540-codex-in-chatgpt).

You can also use Codex with an API key, but this requires [additional setup](https://developers.openai.com/codex/auth#sign-in-with-an-api-key).

## Docs

- [**Codex Documentation**](https://developers.openai.com/codex)
- [**Contributing**](./docs/contributing.md)
- [**Installing & building**](./docs/install.md)
- [**Open source fund**](./docs/open-source-fund.md)

</details>

This repository is licensed under the [Apache-2.0 License](LICENSE).
