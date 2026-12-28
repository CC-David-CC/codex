#!/usr/bin/env python3
"""Curated WebOS adapter for Codex. All protocol translation belongs to LiteLLM."""
from __future__ import annotations

import argparse
from contextlib import contextmanager
import fcntl
import getpass
import http.client
import queue
import threading
import json
import os
import re
import copy
import thinking_policy as thinking
from pathlib import Path
import secrets
import shutil
import signal
import socket
import stat
import subprocess
import sys
import tempfile
import time
from uuid import UUID, uuid4
from urllib import error, request

VERSION = "0.179.0"
LITELLM_VERSION = "1.109.1"
BASE = "https://api.ksu.codes/v1"
# Keep the provider ID recorded in existing WebOS sessions for resume.
PROVIDER = "ncodex_webos"
ROOT = Path(__file__).resolve().parent
OUTPUT_TOKENS = None  # Absence means provider default, not an invented numeric ceiling.
TIMEOUT = 800040
RETIRED_CPU = frozenset({"qwen4-llm-49-cpu", "qwen4-llm-60-cpu", "qwen4-r730-cpu"})


def say(message: str) -> None:
    print(message, file=sys.stderr, flush=True)


def config_dir() -> Path:
    return Path(os.environ.get("XDG_CONFIG_HOME", str(Path.home() / ".config"))) / "qcodex"


def data_dir() -> Path:
    return Path(os.environ.get("XDG_DATA_HOME", str(Path.home() / ".local/share"))) / "qcodex"


def cache_dir() -> Path:
    return Path(os.environ.get("XDG_CACHE_HOME", str(Path.home() / ".cache"))) / "qcodex"


def private_dir(path: Path) -> Path:
    if path.is_symlink():
        raise RuntimeError(f"Refusing a symlink for a private Qcodex directory: {path}")
    path.mkdir(mode=0o700, parents=True, exist_ok=True)
    if not path.is_dir() or path.stat().st_uid != os.getuid():
        raise RuntimeError(f"Private directory is not owned by this user: {path}")
    path.chmod(0o700)
    return path


def atomic_write(path: Path, content: bytes, mode: int = 0o600) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, name = tempfile.mkstemp(prefix=f".{path.name}-", dir=path.parent)
    try:
        os.fchmod(fd, mode)
        with os.fdopen(fd, "wb") as stream:
            stream.write(content)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(name, path)
    finally:
        if os.path.lexists(name):
            os.unlink(name)


def write_json(path: Path, value: object) -> None:
    atomic_write(path, (json.dumps(value, indent=2) + "\n").encode())


def load_registry(listing=None) -> dict:
    registry = json.loads((ROOT / "models.json").read_text())
    if registry.get("schema") != 1 or not registry.get("worker_groups"):
        raise RuntimeError("Invalid model registry")
    if listing is not None:
        groups = []
        for entry in listing:
            info = entry.get("webos", {})
            if info.get("schema") != 1 or info.get("kind") not in ("worker_group","nemochonk"):
                continue
            key = entry.get("id", "")
            nano = info["kind"] == "nemochonk"
            if nano and info.get("processor") != "gpu":
                raise RuntimeError("Unexpected Nano deployment")
            match = re.fullmatch(("nemochonk-" if nano else "qwen4-") + r"([a-z0-9]+(?:-[a-z0-9]+)*)-(cpu|gpu)", key)
            if (not match or len(key)>80 or match.groups() != (info.get("host"), info.get("processor"))
                    or type(info.get("maintenance")) is not bool or type(info.get("vision")) is not bool
                    or type(info.get("slots")) is not int or info["slots"] < int(not info["maintenance"])
                    or type(info.get("hardware")) is not str or not info["hardware"].isprintable()
                    or len(info["hardware"]) > 100
                    or type(info.get("context_tokens")) is not int or not 1024 <= info["context_tokens"] <= 800000
                    or type(info.get("max_output_tokens")) is not int or not 0 < info["max_output_tokens"] <= 400000):
                raise RuntimeError("Malformed WebOS worker capabilities.")
            if (key in RETIRED_CPU
                    or info["host"] in registry.get("excluded_hosts", [])):
                continue
            # Older launchers reject the entire catalog above 400K. The server
            # advertises the larger verified window separately during rollout.
            context = info.get("native_context_tokens", info["context_tokens"])
            if type(context) is not int or not info["context_tokens"] <= context <= 800000:
                raise RuntimeError("Malformed WebOS native context.")
            groups.append(dict(info, context_tokens=context))
        if not groups:
            raise RuntimeError("No participating worker groups available.")
        registry["worker_groups"] = groups
        registry["discovered"] = True
    workers = []
    single_nano = sum(g.get("kind") == "nemochonk" for g in registry.get("worker_groups", [])) == 1
    for group in registry.get("worker_groups", []):
        host, processor = group["host"], group["processor"]
        if processor not in ("cpu", "gpu") or type(group["vision"]) is not bool or group["slots"] < int(not group.get("maintenance")):
            raise RuntimeError("Invalid Qwen worker group")
        model = dict(registry["defaults"])
        if "context_tokens" in group:
            context = group["context_tokens"]
            model.update(context_window=context, max_context_window=context,
                         auto_compact_token_limit=min(600000, context * 8 // 10),
                         context_status=f"{context} tokens including generated output",
                         max_output_tokens=group["max_output_tokens"])
        if processor == "cpu":
            model["thinking"] = dict(model["thinking"], modes={"none":model["thinking"]["modes"]["none"]},
                                     evidence="Qwen4 CPU uses greedy decoding with thinking off. Tools are unavailable.")
            model["thinking_mode"] = "none"
        model["input_modalities"] = ["text", "image"] if group["vision"] else ["text"]
        alias = f"{host}-{processor}"
        slots = group["slots"]
        model.update(id=f"qwen4-{alias}", alias=alias, label=f"qwen4-{alias}",
                     description=f"{group['hardware']} · {slots} {'slot' if slots == 1 else 'slots'}",
                     roles=[], worker_group=group)
        if group.get("kind") == "nemochonk":
            model.update(id=f"nemochonk-{alias}", label=f"nemochonk-{alias}",
                         roles=["chonk","nemochonk"] if single_nano else [], thinking_mode="low",
                         context_status=f"{model['context_window']} tokens including generated output")
            model["thinking"] = dict(model["thinking"],
                modes={k:dict(v,description="Max (NemoChonk)") if k=="xhigh" else v
                       for k,v in model["thinking"]["modes"].items() if k in ("low","high","xhigh")},
                evidence="PCC NemoChonk supports Low, High and Max (xhigh). Greedy decoding.")
        workers.append(model)
    registry["models"] = items = workers
    ids = [m["id"] for m in items]
    names = [name for m in items for name in [m["id"], m["alias"], *m["roles"]]]
    if len(ids) != len(set(ids)) or len(names) != len(set(names)):
        raise RuntimeError("Duplicate model or alias in registry")
    if registry.get("discovered") and registry["default_model"] not in ids:
        registry["default_model"] = next((m["id"] for m in items if m["id"].endswith("-gpu")
                                          and not m["worker_group"]["maintenance"]), ids[0])
    if registry["default_model"] not in ids:
        raise RuntimeError("Default model has no route")
    return registry


def resolve_model(value: str, registry: dict) -> str:
    for model in registry["models"]:
        if value in [model["id"], model["alias"], *model["roles"]]:
            return model["id"]
    raise RuntimeError(f"Model {value!r} is not in the curated registry. Run: qcodex models")


def defaults(registry: dict) -> dict:
    return {"schema": 1, "default_model": registry["default_model"]}


def load_settings(registry: dict) -> dict:
    path = config_dir() / "webos-settings.json"
    if not path.exists():
        return defaults(registry)
    if path.is_symlink():
        raise RuntimeError(f"Refusing symlink settings file: {path}")
    obj = json.loads(path.read_text())
    if obj.get("schema") != 1:
        raise RuntimeError(f"Unsupported settings schema: {path}")
    # Ignore retired preferences when reading older installations. Never
    # translate a user-supplied speed into a guessed processor.
    retired = {"qwen4-" + speed for speed in ("xslow", "slow", "fast", "xfast")}
    if obj["default_model"] in retired:
        obj["default_model"] = registry["default_model"]
    if obj["default_model"] in RETIRED_CPU:
        say("Saved CPU group retired. Using " + registry["default_model"] + " for this launch.")
        obj["default_model"] = registry["default_model"]
    if registry.get("discovered") and obj["default_model"] not in {m["id"] for m in registry["models"]}:
        # Keep the old preference on disk. An explicit -m still works.
        if not re.fullmatch(r"(?:qwen4-[a-z0-9-]+-(?:gpu|cpu)|nemochonk-[a-z0-9-]+-gpu)", obj["default_model"]):
            raise RuntimeError("Invalid saved default")
    else:
        obj["default_model"] = resolve_model(obj["default_model"], registry)
    for field in ("model_settings", "reasoning_settings"):
        if isinstance(obj.get(field), dict):
            for name in retired:
                obj[field].pop(name, None)
    overrides = obj.get("model_settings", {})
    if not isinstance(overrides, dict):
        raise RuntimeError("model_settings must be a JSON object")
    for model_id in overrides:
        if not re.fullmatch(r"(?:qwen4-[a-z0-9-]+-(?:gpu|cpu)|nemochonk-[a-z0-9-]+-gpu)", model_id):
            raise RuntimeError("Saved model_settings keys must be canonical model IDs")
    reasoning_settings = obj.get("reasoning_settings", {})
    if not isinstance(reasoning_settings, dict):
        raise RuntimeError("reasoning_settings must be an object")
    for model_id, options in reasoning_settings.items():
        if not re.fullmatch(r"(?:qwen4-[a-z0-9-]+-(?:gpu|cpu)|nemochonk-[a-z0-9-]+-gpu)", model_id) or not isinstance(options, dict):
            raise RuntimeError("Reasoning settings require canonical model IDs and objects")
        if set(options) - set(THINKING_FIELDS):
            raise RuntimeError("Unknown saved reasoning setting")
    return obj


def set_default(value: str, registry: dict) -> None:
    chosen = resolve_model(value, registry)
    folder = private_dir(config_dir())
    with (folder / "settings.lock").open("a") as lock:
        os.chmod(lock.name, 0o600)
        fcntl.flock(lock, fcntl.LOCK_EX)
        current = load_settings(registry)
        current["default_model"] = chosen
        write_json(folder / "webos-settings.json", current)
    print(f"Qcodex default: {chosen}")


def key_path() -> Path:
    return config_dir() / "webos-api-key"


def read_key_file(path: Path) -> str:
    flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0)
    fd = os.open(path, flags)
    with os.fdopen(fd, "r", encoding="utf-8") as stream:
        info = os.fstat(stream.fileno())
        if not stat.S_ISREG(info.st_mode) or info.st_uid != os.getuid() or info.st_mode & 0o077:
            raise RuntimeError(f"Key must be a user-owned private file. Run: chmod 600 {path}")
        key = stream.read(8193).strip()
    if not key or len(key) > 8192 or any(c.isspace() for c in key):
        raise RuntimeError(f"Invalid or empty key file: {path}")
    return key


def discovery(key: str) -> list[dict]:
    status, listing = http_json(BASE + "/models", key, timeout=10)
    if status == 401:
        raise RuntimeError("WebOS rejected the key (HTTP 401). Check the key or run qcodex key --replace.")
    if status != 200:
        raise RuntimeError(f"WebOS model discovery returned HTTP {status}.")
    if not isinstance(listing, dict) or not isinstance(listing.get("data"), list) or not listing["data"]:
        raise RuntimeError("No WebOS workers are registered.")
    return listing["data"]


def check_models(key: str) -> set[str]:
    rows = discovery(key)
    load_registry(rows)
    return {m["id"] for m in rows if m.get("webos", {}).get("maintenance") is True}


def enabled_models(models: list[dict], selected: str | None = None) -> list[dict]:
    if models and all(m["worker_group"].get("schema") == 1 for m in models):
        active = [m for m in models if not m["worker_group"]["maintenance"]]
        if selected and not any(m["id"] == selected for m in active):
            raise RuntimeError(f"{selected} is unavailable. Choose a worker with -m.")
        return active
    if not key_path().exists():
        return models
    try:
        paused = check_models(read_key_file(key_path()))
    except (RuntimeError, OSError, ValueError) as exc:
        say(f"Maintenance status unavailable ({exc}). Showing configured groups.")
        return models
    if selected in paused:
        raise RuntimeError(f"{selected} is offline for maintenance. Choose another group with -m.")
    return [m for m in models if m["id"] not in paused]


def get_key(*, verify: bool = False, replace: bool = False) -> str:
    path = key_path()
    if not replace and os.path.lexists(path):
        key = read_key_file(path)
        if verify:
            check_models(key)
        return key
    if not sys.stdin.isatty():
        raise RuntimeError("Enter the WebOS key in an interactive terminal.")
    say("Enter your WebOS API key. It is not displayed in the terminal.")
    value = getpass.getpass("WebOS API key (saved privately): ").strip()
    if not value or len(value) > 8192 or any(c.isspace() for c in value):
        raise RuntimeError("Invalid or empty WebOS API key.")
    check_models(value)
    private_dir(config_dir())
    if replace:
        atomic_write(path, (value + "\n").encode())
        return value
    # A concurrent launch must never overwrite a newly saved key.
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, "w") as stream:
        stream.write(value + "\n")
        stream.flush()
        os.fsync(stream.fileno())
    say(f"Saved key: {path} (0600)")
    return value


def bridge_venv() -> Path:
    return data_dir() / "venv"


def codex_binary() -> str:
    # A versioned launcher and its native runtime are released together.
    root = data_dir()
    if ROOT.name == "launcher" and (ROOT.parent / "runtime").is_dir():
        root = ROOT.parent
    binary = root / "runtime" / "bin" / "codex"
    if not os.access(binary, os.X_OK):
        raise RuntimeError(f"Qcodex executable is missing: {binary}")
    return str(binary)


def codex_home() -> Path:
    # An actual product boundary: native Codex selection persistence must not
    # modify the regular OpenAI Codex configuration or authentication.
    return data_dir() / "codex-home"


def prepare_codex_home() -> Path:
    home = private_dir(codex_home())
    file = home / "config.toml"
    if not os.path.lexists(file):
        try:
            fd = os.open(file, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
            with os.fdopen(fd, "w") as out:
                out.write('# Qcodex-only preferences. Ordinary ~/.codex is untouched.\n'
                          'approval_policy = "on-request"\n'
                          'sandbox_mode = "workspace-write"\n')
        except FileExistsError:
            pass
    return home


RESOURCE_FIELDS = ("context_window", "auto_compact_token_limit", "output_tokens", "tool_output_tokens")
THINKING_FIELDS = ("thinking_mode", "reasoning_budget")
POLICY_FIELDS = RESOURCE_FIELDS + THINKING_FIELDS


def token_count(value: str) -> int:
    """Decimal k/m; explicit Ki/Mi for binary. Never silently round fractions."""
    match = re.fullmatch(r"([0-9]+(?:[_,][0-9]+)*)(k|m|ki|mi)?", str(value).strip(), re.I)
    if not match:
        raise RuntimeError(f"Invalid token count {value!r}; use 400000, 400k, 1m, or 256Ki")
    number = int(match[1].replace("_", "").replace(",", ""))
    number *= {None: 1, "k": 1000, "m": 1000000, "ki": 1024, "mi": 1048576}[
        match[2].lower() if match[2] else None]
    if not 0 < number < 2**63:
        raise RuntimeError("A positive token count fitting a signed 64-bit integer is required")
    return number


def resolve_policy(model: dict, overrides: dict | None = None) -> dict:
    """One policy per canonical model, consumed by BOTH catalog and routes."""
    changes = overrides or {}
    unknown = set(changes) - set(POLICY_FIELDS)
    if unknown:
        raise RuntimeError(f"Unknown model settings: {sorted(unknown)}")
    resolved = copy.deepcopy(model)
    for key in ("context_window", "auto_compact_token_limit", "tool_output_tokens"):
        if key in changes and (type(changes[key]) is not int or changes[key] <= 0):
            raise RuntimeError(f"{key} must be a positive integer")
    context = changes.get("context_window", model["context_window"])
    if context > model["max_context_window"]:
        raise RuntimeError(f"{model['alias']}: requested context {context:,} exceeds the published "
                           f"WebOS-hosted profile of {model['max_context_window']:,}. "
                           "See qcodex settings for the configured context window.")
    # When changing only the context window, select a useful compaction trigger
    # within it. An explicitly chosen trigger is NEVER silently clamped.
    compact = changes.get("auto_compact_token_limit", min(model["auto_compact_token_limit"], context * 8 // 10))
    native_max = context * 9 // 10
    if not 0 < compact <= native_max:
        raise RuntimeError(f"{model['alias']}: --compact-at must be between 1 and {native_max:,} "
                           f"for context {context:,}. Codex itself clamps this threshold at 90% "
                           "of context; choose an earlier trigger rather than a misleading value.")
    output = changes.get("output_tokens", model.get("output_tokens"))
    if output is not None:
        if type(output) is not int or output <= 0:
            raise RuntimeError("output_tokens must be null (provider) or a positive integer")
        if output > model["max_output_tokens"]:
            raise RuntimeError(f"{model['alias']}: WebOS documents an output maximum of "
                               f"{model['max_output_tokens']:,}, not {output:,}")
        if output >= context:
            raise RuntimeError("Output must leave room for input within this model's context")
    tool_output = changes.get("tool_output_tokens", model.get("tool_output_tokens", 10000))
    if tool_output >= context:
        raise RuntimeError("An individual tool-output allowance must be smaller than context")
    resolved.update(context_window=context, auto_compact_token_limit=compact,
                    output_tokens=output, tool_output_tokens=tool_output)
    mode, budget = thinking.validate(model, changes.get("thinking_mode", model.get("thinking_mode", "provider")),
                                     changes.get("reasoning_budget", model.get("reasoning_budget")))
    resolved.update(thinking_mode=mode, reasoning_budget=budget)
    return resolved


def resolved_models(registry: dict, settings: dict | None = None,
                    selected: str | None = None, overrides: dict | None = None) -> list[dict]:
    saved = (settings or {}).get("model_settings", {})
    result = []
    for model in registry["models"]:
        changes = dict(saved.get(model["id"], {}))
        changes.update((settings or {}).get("reasoning_settings", {}).get(model["id"], {}))
        if model["worker_group"].get("processor") == "cpu":
            changes.pop("thinking_mode", None)
            changes.pop("reasoning_budget", None)
        if model["id"] == selected:
            changes.update(overrides or {})
        result.append(resolve_policy(model, changes))
    return result


def configure_model(registry: dict, selected: str, changes: dict, reset: bool = False) -> None:
    folder = private_dir(config_dir())
    with (folder / "settings.lock").open("a") as lock:
        os.chmod(lock.name, 0o600)
        fcntl.flock(lock, fcntl.LOCK_EX)
        settings = load_settings(registry)
        model_settings = settings.setdefault("model_settings", {})
        reasoning_settings = settings.setdefault("reasoning_settings", {})
        new = {} if reset else dict(model_settings.get(selected, {}))
        if not reset:
            new.update(reasoning_settings.get(selected, {}))
        new.update(changes)
        model = next(m for m in registry["models"] if m["id"] == selected)
        resolve_policy(model, new)  # Validate BEFORE committing.
        # Resource policy and reasoning policy are different domains; both are
        # resolved once into a model policy. v4/v5 can ignore reasoning_settings
        # on rollback without losing the original context/output preferences.
        for group, fields in ((model_settings, RESOURCE_FIELDS), (reasoning_settings, THINKING_FIELDS)):
            subset = {k: v for k, v in new.items() if k in fields}
            if subset:
                group[selected] = subset
            else:
                group.pop(selected, None)
        write_json(folder / "webos-settings.json", settings)
    print("Saved for new Qcodex sessions; already-running sessions are unchanged.")
    display_settings(registry, selected)


def display_settings(registry: dict, selected: str | None = None) -> None:
    settings = load_settings(registry)
    print("Alias       Context       Compact at    Output (per request)    Tool output")
    for m in resolved_models(registry, settings):
        if selected and m["id"] != selected:
            continue
        output = f"up to {m['max_output_tokens']:,}" if m["output_tokens"] is None else f"{m['output_tokens']:,}"
        print(f"{m['alias']:11} {m['context_window']:>11,}   {m['auto_compact_token_limit']:>11,}    "
              f"{output:22} {m['tool_output_tokens']:>10,}")
        if selected:
            print(f"  Input and reply share {m['context_window']:,} tokens. "
                  f"The server allows up to {m['max_output_tokens']:,} reply tokens.")
            print(f"  The worker reports {m['max_context_window']:,} tokens via {m['context_source']}."
                  if registry.get("discovered") else "  Using the offline model list.")
            print(f"  Thinking is {thinking.encode(*thinking.effective(m))}. {m['thinking']['evidence']}")
            print("  WebOS thinking fields " + json.dumps(thinking.parameters(m), sort_keys=True))
    print("Available space and credit can reduce the reply limit.")
    print("Compaction starts summarizing the conversation at the selected threshold.")
    print("k=1000, Ki=1024, m=1000000.")


def check_codex_config() -> None:
    """Do not let saved global context settings silently defeat model switching."""
    file = codex_home() / "config.toml"
    if not file.exists():
        return
    import tomllib
    config = tomllib.loads(file.read_text())
    forbidden = {"model_context_window", "model_auto_compact_token_limit", "model_catalog_json"}
    clashes = sorted(set(config) & forbidden)
    if clashes:
        raise RuntimeError(f"Global overrides in {file} conflict with per-model settings: "
                           f"{', '.join(clashes)}. Move your desired values to 'qcodex configure MODEL' "
                           "and remove those top-level keys. The file has not been changed.")


def catalog_payload(models: list[dict]) -> dict:
    return {"models": [{
        "slug": m["id"], "display_name": m["label"], "description": m["description"],
        "base_instructions": ("Answer using the supplied conversation. This CPU worker is read-only and has no tools. "
                              "Do not claim to have inspected files or performed actions."
                              if m["worker_group"]["processor"] == "cpu" else
            "You are an assistant for software engineering and writing. Follow the user's goal and "
            "repository instructions. Inspect before changing files, use tools when needed, preserve "
            "existing work, and verify changes with relevant tests. Use read_file for known local "
            "text or source paths when it is available. Report unverified results honestly. "
            "When a goal finishes, report the result of the work. QCodex displays the settled "
            "worker token counts and CC charge after the turn ends."
        ),
        "default_reasoning_level": thinking.encode(*thinking.effective(m)),
        "supported_reasoning_levels": thinking.selectors(m),
        "shell_type": "shell_command", "visibility": "list",
        "supported_in_api": True, "priority": i, "support_verbosity": False,
        "supports_reasoning_summary_parameter": False,
        "truncation_policy": {"mode": "tokens", "limit": m.get("tool_output_tokens", 10000)},
        "context_window": m["context_window"], "max_context_window": m["max_context_window"],
        "auto_compact_token_limit": m["auto_compact_token_limit"],
        "effective_context_window_percent": 95,
        "input_modalities": m.get("input_modalities", ["text"]), "experimental_supported_tools": [] if m["worker_group"]["processor"] == "cpu" else ["read_file"],
    } for i, m in enumerate(models)]}


def bridge_payload(models: list[dict], timeout: int = TIMEOUT, upstream: str = BASE) -> dict:
    routes = []
    for model in models:
        params = {"model": "custom_openai/" + model["id"], "api_base": upstream,
                  "api_key": "os.environ/WEBOS_API_KEY", "timeout": timeout,
                  "stream_timeout": timeout, "max_retries": 0}
        # Do NOT send null, zero, 8192, or a LiteLLM-generated fallback.
        # Runtime checks inspect the ACTUAL outgoing HTTP JSON for omission.
        if model.get("output_tokens") is not None:
            params["max_tokens"] = model["output_tokens"]
        routes.append({"model_name": model["id"], "litellm_params": params})
    return {
        "model_list": routes,
        "general_settings": {"master_key": "os.environ/QCODEX_LOCAL_TOKEN"},
        "router_settings": {"num_retries": 0, "timeout": timeout},
        "litellm_settings": {"request_timeout": timeout, "num_retries": 0,
                             "turn_off_message_logging": True,
                             "callbacks": ["webos_hook.proxy_handler_instance"]},
    }


def check_registry(models: list[dict]) -> None:
    for model in models:
        resolve_policy(model)
    ids = [m["id"] for m in models]
    cat = [m["slug"] for m in catalog_payload(models)["models"]]
    routes = [m["model_name"] for m in bridge_payload(models)["model_list"]]
    if not ids or len(ids) != len(set(ids)) or ids != cat or ids != routes:
        raise RuntimeError("Registry invariant failed: catalog and routes must be identical")


def local_opener():
    # Loopback credentials must not be sent through a configured corporate proxy.
    return request.build_opener(request.ProxyHandler({}))


def http_json(url: str, token: str | None, payload: dict | None = None, timeout: float = 3,
              *, extra_headers: dict | None = None) -> tuple[int, dict]:
    headers = {"Content-Type": "application/json", **(extra_headers or {})}
    if token is not None:
        headers["Authorization"] = "Bearer " + token
    req = request.Request(url, data=None if payload is None else json.dumps(payload).encode(),
                          headers=headers)
    opener = local_opener() if url.startswith("http://127.0.0.1:") else request.build_opener()
    try:
        with opener.open(req, timeout=timeout) as response:
            return response.status, json.loads(response.read(8_000_000))
    except error.HTTPError as exc:
        raw = exc.read(16000).decode("utf-8", "replace")
        try:
            body = json.loads(raw)
        except ValueError:
            body = {"error": raw}
        return exc.code, body


def free_port() -> int:
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


def tip_queue(watch: bool, as_json: bool) -> int:
    token = get_key()
    previous = None
    while True:
        status, payload = http_json(f"{BASE}/tip-queue", token, timeout=5)
        if status != 200:
            raise RuntimeError(f"Side-question queue unavailable (HTTP {status}).")
        rows = payload.get("requests") if isinstance(payload, dict) else None
        if not isinstance(rows, list) or any(
            not isinstance(row, dict)
            or row.get("state") not in ("waiting", "generating")
            or not isinstance(row.get("tier"), str)
            for row in rows
        ):
            raise RuntimeError("Invalid side-question queue response.")
        if rows != previous:
            if as_json:
                print(json.dumps({"requests": rows}), flush=True)
            else:
                lines = []
                for row in rows:
                    state = {"waiting": "Waiting for", "generating": "Running on"}[row["state"]]
                    line = f"{state} {row['tier']}"
                    if row.get("thread"):
                        line += f"  ·  chat {row['thread']}"
                    elif row.get("tip"):
                        line += f"  ·  tip {row['tip']}"
                    lines.append(line)
                print("\n".join(lines) or "No pending saved tips or side questions.", flush=True)
            previous = rows
        if not watch:
            return 0
        time.sleep(1)


def stop_process(proc: subprocess.Popen, group: bool = False) -> None:
    if proc.poll() is not None:
        return
    try:
        if group:
            os.killpg(proc.pid, signal.SIGTERM)
        else:
            proc.terminate()
        proc.wait(timeout=5)
    except subprocess.TimeoutExpired:
        if group:
            os.killpg(proc.pid, signal.SIGKILL)
        else:
            proc.kill()
        proc.wait(timeout=5)
    except ProcessLookupError:
        pass


def clean_bridge_env(key: str, token: str) -> dict:
    env = os.environ.copy()
    for name in ("PYTHONPATH", "PYTHONHOME", "OPENAI_API_KEY", "OPENAI_BASE_URL", "NVIDIA_API_KEY", "NVIDIA_NIM_API_KEY"):
        env.pop(name, None)
    env.update(WEBOS_API_KEY=key, QCODEX_LOCAL_TOKEN=token, LITELLM_LOG="ERROR",
               LITELLM_LOCAL_MODEL_COST_MAP="True", DO_NOT_TRACK="true", PYTHONNOUSERSITE="1")
    no_proxy = env.get("NO_PROXY", env.get("no_proxy", ""))
    env["NO_PROXY"] = env["no_proxy"] = no_proxy + ",127.0.0.1,localhost"
    return env


@contextmanager
def bridge(models: list[dict], key: str, directory: Path, venv: Path,
           timeout: int = TIMEOUT,
           upstream: str = BASE):
    check_registry(models)
    exe = venv / "bin/litellm"
    if not exe.is_file():
        raise RuntimeError(f"LiteLLM executable missing from the Qcodex environment: {exe}")
    # The official LiteLLM pre-call hook is the only model-specific adaptation.
    # All Responses/Chat translation remains inside LiteLLM.
    write_json(directory / "thinking-models.json", models)
    for module in ("thinking_policy.py", "webos_hook.py"):
        shutil.copyfile(ROOT / module, directory / module)
    write_json(directory / "bridge.json", bridge_payload(models, timeout, upstream))
    token = "sk-qcodex-" + secrets.token_hex(32)
    port = free_port()
    log = directory / "bridge.log"
    # The tiny bind/release window cannot be made atomic for a separate CLI.
    # Readiness requires our unguessable auth token and exact registry; another
    # process on that port must never be mistaken for our gateway.
    with log.open("wb") as stream:
        log.chmod(0o600)
        proc = subprocess.Popen([str(venv / "bin/python"), str(exe), "--config", str(directory / "bridge.json"),
                                 "--host", "127.0.0.1", "--port", str(port)],
                                stdin=subprocess.DEVNULL, stdout=stream, stderr=subprocess.STDOUT,
                                cwd=directory, env=clean_bridge_env(key, token), start_new_session=True)
    try:
        end = time.monotonic() + 90
        while time.monotonic() < end:
            if proc.poll() is not None:
                raise RuntimeError(f"LiteLLM exited during startup with code {proc.returncode}")
            try:
                status, body = http_json(f"http://127.0.0.1:{port}/v1/models", token)
                ids = {m.get("id") for m in body.get("data", [])}
                if status == 200 and ids == {m["id"] for m in models}:
                    break
            except (OSError, ValueError, TypeError, AttributeError):
                pass
            time.sleep(0.2)
        else:
            raise RuntimeError("Local bridge did not become ready within 90 seconds")
        yield port, token
    except (RuntimeError, OSError, ValueError):
        text = log.read_text(errors="replace")[-8000:]
        text = text.replace(key, "[WebOS KEY REDACTED]").replace(token, "[LOCAL TOKEN REDACTED]")
        if text.strip():
            folder = private_dir(cache_dir())
            atomic_write(folder / "last-bridge-error.log", text.encode())
            say(f"Redacted startup diagnostics: {folder / 'last-bridge-error.log'}")
        raise
    finally:
        stop_process(proc, group=True)


def codex_command(binary: str, port: int | None, catalog: Path, selected: str,
                  forwarded: list[str], timeout: int, output_limits: dict | None = None) -> list[str]:
    if port is None:
        endpoint = BASE
        auth = f'auth = {{ command = {json.dumps(str(ROOT / "qcodex.py"))}, args = ["_provider-token"] }}'
    else:
        endpoint = f"http://127.0.0.1:{port}/v1"
        auth = 'env_key = "QCODEX_LOCAL_TOKEN"'
    if output_limits:
        value = json.dumps(output_limits, separators=(",", ":"))
        auth += ', http_headers = { "X-Qcodex-Output-Limits" = ' + json.dumps(value) + ' }'
    provider = (f'model_providers.{PROVIDER} = {{ name = "WebOS Qcodex", '
                f'base_url = {json.dumps(endpoint)}, {auth}, '
                f'wire_api = "responses", requires_openai_auth = false, request_max_retries = 0, '
                f'stream_max_retries = 0, stream_idle_timeout_ms = {timeout * 1000}, '
                'capabilities = { remote_compaction = "unsupported" } }')
    # Context and compaction belong to the MODEL CATALOG, not global -c flags:
    # switching models in /model must also switch their context policies.
    return [binary, "-c", provider, "-c", f"model_provider={PROVIDER}",
            "-c", "model_catalog_json=" + json.dumps(str(catalog)),
            "-c", 'web_search="disabled"', "-c", "show_raw_agent_reasoning=true",
            "-c", "hide_agent_reasoning=false", "-c", 'model_reasoning_summary="none"',
            # app-server loads its default from config, independently of the TUI -m flag.
            "-c", "model=" + json.dumps(selected), "-m", selected, *forwarded]


def validate_forwarded(args: list[str]) -> None:
    # Preserve native arguments verbatim, but prohibit inconsistent routing.
    reserved = ("model", "model_provider", "model_providers", "model_catalog_json",
                "model_context_window", "model_auto_compact_token_limit", "model_reasoning_effort")
    for index, value in enumerate(args):
        if value == "--":
            break
        if value in ("-m", "--model") or value.startswith("--model="):
            raise RuntimeError("Place Qcodex -m MODEL before native commands: qcodex -m llm-49-gpu exec ...")
        if value in ("--oss", "--local-provider") or value.startswith("--local-provider="):
            raise RuntimeError("Use ordinary codex for another provider; qcodex routes only to WebOS.")
        conf = None
        if value in ("-c", "--config") and index + 1 < len(args):
            conf = args[index + 1]
        elif value.startswith("--config="):
            conf = value.split("=", 1)[1]
        elif value.startswith("-c") and len(value) > 2 and "=" in value:
            conf = value[2:]
        if conf:
            key = conf.split("=", 1)[0].strip()
            if any(key == name or key.startswith(name + ".") for name in reserved):
                raise RuntimeError("Use Qcodex --model/--context-window/--compact-at/--thinking options, not conflicting global -c overrides.")


def terminate_launcher(*_):
    raise SystemExit(143)


def launch(registry: dict, selected: str, forwarded: list[str], models: list[dict], timeout: int) -> int:
    binary = codex_binary()
    validate_forwarded(forwarded)
    get_key()
    models = enabled_models(models, selected)
    home = prepare_codex_home()
    check_codex_config()
    with tempfile.TemporaryDirectory(prefix="qcodex-") as name:
        directory = Path(name)
        catalog = directory / "models.json"
        write_json(catalog, catalog_payload(models))
        env = os.environ.copy()
        for var in ("WEBOS_API_KEY", "NVIDIA_API_KEY", "NVIDIA_NIM_API_KEY", "OPENAI_API_KEY"):
            env.pop(var, None)
        env.pop("QCODEX_LOCAL_TOKEN", None)
        env.update(QCODEX_PCC_MANIFESTS=str(private_dir(home / "pcc-prefix-v1")),
                   QCODEX_WORKFLOW_MODEL=selected, QCODEX_WORKERS=",".join(m["id"] for m in models),
                   QCODEX_LAUNCHER="qcodex", QCODEX_PLACEMENT_HELPER=str(ROOT / "qcodex.py"),
                   CODEX_HOME=str(home))
        env.pop("QCODEX_FLEET_REMOTE", None)
        for i, value in enumerate(forwarded):
            if value == "--":
                break
            if value == "--remote" and i+1 < len(forwarded):
                env["QCODEX_FLEET_REMOTE"] = forwarded[i+1]
            elif value.startswith("--remote="):
                env["QCODEX_FLEET_REMOTE"] = value.split("=",1)[1]
        policy = next(m for m in models if m["id"] == selected)
        effort = thinking.encode(*thinking.effective(policy))
        limits = {m["id"]: m["output_tokens"] for m in models if m.get("output_tokens") is not None}
        command = codex_command(binary, None, catalog, selected,
            ["-c", "model_reasoning_effort=" + json.dumps(effort), *forwarded], timeout, limits)
        say(f"Qcodex {VERSION} | {selected}")
        output_label = "remaining context and available credit" if policy.get("output_tokens") is None else f"{policy['output_tokens']:,} tokens"
        say(f"Context {policy['context_window']:,} | compact at {policy['auto_compact_token_limit']:,} | output: {output_label}")
        say(f"Thinking selection: {effort}; {policy['thinking']['evidence']}")
        say("WebOS thinking fields: " + json.dumps(thinking.parameters(policy), sort_keys=True))
        budget = policy.get("reasoning_budget")
        output = policy.get("output_tokens") or policy.get("provider_output_default")
        if budget is not None and output is not None and (budget == -1 or budget >= output):
            say("Note: total output may stop generation before this reasoning budget; no output cap was raised automatically.")
        say("Use /workers to choose a worker, /btw for a side question, /tree for forks or /jobs for receipts.")
        if policy.get("output_tokens") and policy["auto_compact_token_limit"] + policy["output_tokens"] >= policy["context_window"]:
            say("Warning: selected output allowance leaves little headroom near compaction; compact earlier for large generations.")
        say(f"Qcodex-only settings/sessions: {home}")
        proc = subprocess.Popen(command, env=env)
        # Ctrl-C belongs to Codex's interactive task cancellation. Do not
        # terminate the client just because the user cancels a model turn.
        old_int = signal.signal(signal.SIGINT, lambda *_: None)
        old_term = signal.signal(signal.SIGTERM, terminate_launcher)
        try:
            return proc.wait()
        finally:
            signal.signal(signal.SIGINT, old_int)
            signal.signal(signal.SIGTERM, old_term)
            stop_process(proc)


def live_probe(model: str, timeout: int) -> int:
    key = get_key()
    say(f"Sending one billable WebOS inference request using {model}.")
    payload = {"model": model, "input": 'Reply with exactly connected.', "stream": False,
               "max_output_tokens": 32}
    if model.startswith("nemochonk-"):
        # Reasoning uses the same output allowance as the visible reply.
        payload.update(max_output_tokens=512, reasoning={"effort": "low"})
    status, body = http_json(BASE + "/responses", key, payload, timeout + 10)
    if status != 200:
        text = json.dumps(body).replace(key, "[REDACTED]")
        raise RuntimeError(f"Live probe HTTP {status}: {text[:1600]}")
    text = "".join(c.get("text", "") for item in body.get("output", [])
                   if item.get("type") == "message" for c in item.get("content", [])
                   if c.get("type") == "output_text").strip()
    if text != "connected":
        raise RuntimeError(f"Live bridge returned HTTP 200, but not the requested complete answer: {text[:200]!r}")
    print(f"PASS: {model} replied {text!r} through the WebOS Responses API.")
    return 0


def doctor(registry: dict, compaction: bool = False) -> int:
    binary = codex_binary()
    result = subprocess.run([binary, "--version"], capture_output=True, text=True, timeout=15)
    if result.returncode:
        raise RuntimeError("codex --version failed")
    print(result.stdout.strip())
    print(f"Qcodex {VERSION}; shared Responses endpoint: {BASE}/responses")
    print(f"Default model: {load_settings(registry)['default_model']}")
    if key_path().exists():
        read_key_file(key_path())
        print(f"Saved WebOS key: present and private ({key_path()})")
    else:
        print("Saved WebOS key: not present; run qcodex key to supply it")
    check_codex_config()
    display_settings(registry)
    if compaction:
        from runtime_check import check_runtime
        check_runtime(bridge_venv(), registry["models"], binary, compaction=True)
    get_key(verify=True)
    print("PASS: authenticated WebOS model discovery. No inference credits used.")
    return 0


def help_text() -> str:
    return """Qcodex for the WebOS model catalog at https://api.ksu.codes/v1

  qcodex --graph NAME [-m MODEL]    Share a Workflows graph across chats
  /tree pcc anchor                  Pin this completed chat turn as the graph base
  /btw --on pcc --tools QUESTION    Allow local read-only tools on this branch
  /btw --on pcc --ahead QUESTION    Run proposal, critique and revision
  /tree pcc save NAME ["quote"]     Save the latest answer or one exact passage
  /tree pcc                         Inspect the named branches and receipts

  qcodex                         Start Codex with the saved default
  qcodex continue-reply --help   Continue a partial assistant reply without tools
  qcodex -m qwen4-llm-60-cpu     Work on llm-60's CPU
  qcodex -m chonk                Use NemoChonk on llm-60 for text, images and tools
  qcodex -m llm-49-gpu -i photo.png   Ask about an image on llm-49's GPU
  qcodex structured -m chonk --json-schema answer.json "Give a color"
  qcodex structured -m llm-49-cpu --grammar-file answer.gbnf "Choose a color"
  qcodex default llm-49-gpu      Change the saved default
  qcodex models [--json]         List groups outside scheduled maintenance
  qcodex copy THREAD --to HOST    Quote a checkpoint copy for another CPU
  qcodex prepare-cpu THREAD [--turn UUID] [--max-cc N]   Quote or prepare CPU side questions
  qcodex cache [clear] --thread UUID [--summary]   Inspect or preview temporary disk copies
  qcodex turn-usage --thread UUID --turn UUID [--summary]   Read one turn receipt
  qcodex goal-usage --goal UUID  Read the goal's settled CC and worker token counts
  qcodex tip-queue --watch       Watch your saved tips and side questions
  qcodex settings [MODEL]        Inspect context and output settings
  qcodex thinking [MODEL]        List supported reasoning levels
  qcodex --thinking high         Set reasoning for this launch
  qcodex -m llm-49-gpu --thinking high --compact-at 320k --yolo
  Click Thinking to expand or collapse a reply, or press F4 and Enter.
  qcodex configure llm-49-gpu --thinking low
  qcodex key                     Save or verify a WebOS key (free)
  qcodex key --replace           Verify and save a different key
  qcodex doctor --live           Send one billable inference request
  qcodex exec 'your prompt'      Run one non-interactive task
  qcodex resume                  Resume a Qcodex session

Use the model ID from qcodex models in the terminal or over a socket.
Use qcodex models to choose a named CPU or GPU group.
Launch options go before native Codex subcommands.
"""


def parse_launch(args: list[str]) -> tuple[dict, list[str]]:
    values = {"model": None, "timeout": TIMEOUT}
    names = {"-m": "model", "--model": "model", "--output-tokens": "output_tokens",
             "--timeout": "timeout", "--context-window": "context_window",
             "--compact-at": "auto_compact_token_limit", "--tool-output-tokens": "tool_output_tokens",
             "--thinking": "thinking_mode", "--reasoning-budget": "reasoning_budget"}
    i = 0
    while i < len(args):
        arg = args[i]
        if arg == "--":
            return values, args[i + 1:]
        key, eq, inline = arg.partition("=")
        if key not in names:
            break
        if eq:
            value = inline
        else:
            i += 1
            if i >= len(args):
                raise RuntimeError(f"Missing value for {key}")
            value = args[i]
        field = names[key]
        if field == "model":
            values[field] = value
        elif field == "thinking_mode":
            values[field] = thinking.normalize_mode(value)
        elif field == "reasoning_budget":
            if value in ("provider", "default"):
                values[field] = None
            elif value in ("-1", "unlimited"):
                values[field] = -1
            elif value == "0":
                values[field] = 0
            else:
                values[field] = token_count(value)
        elif field == "output_tokens" and value == "provider":
            values[field] = None
        elif field == "timeout":
            try:
                seconds = int(value)
            except ValueError:
                raise RuntimeError("--timeout must be positive whole seconds") from None
            if seconds <= 0:
                raise RuntimeError("--timeout must be positive whole seconds")
            values[field] = seconds
        else:
            values[field] = token_count(value)
        i += 1
    return values, args[i:]


def copy_request(thread, target=None, *, confirm=None, max_cc=None, job=None):
    """Quote by default. A receipt lookup never resends a transfer."""
    query = dict(thread=str(thread))
    if job is not None:
        if target is not None or confirm is not None or max_cc is not None:
            raise RuntimeError("Use --status JOB by itself to check an earlier transfer.")
        query.update(action="copy-status", job=str(job))
    else:
        if not target or not re.fullmatch("[a-z0-9]+(?:-[a-z0-9]+)*", target):
            raise RuntimeError("Specify the destination machine with --to HOST.")
        query.update(action="quote-copy", target=f"qwen4-{target}-cpu")
        if confirm is not None or max_cc is not None:
            if (not confirm or not re.fullmatch(r"[0-9a-f-]{36}\.[0-9]{10}\.[0-9a-f]{64}", confirm)
                    or type(max_cc) is not int or not 0 < max_cc <= 8192):
                raise RuntimeError("Use --confirm and --max-cc from the same transfer quote.")
            op, expires, quote = confirm.split(".")
            query.update(action="copy", job=str(UUID(op)), expires=int(expires), quote=quote, max_cc=max_cc)
    advice = (f" Check qcodex copy {thread} --status {query['job']}." if confirm else "")
    try:
        code, row = http_json(BASE + "/chat-cache", get_key(), query, timeout=910 if confirm else 180)
    except (OSError, ValueError, http.client.HTTPException) as err:
        raise RuntimeError("Transfer response unavailable." + advice) from err
    if code != 200:
        error = row.get("error") if isinstance(row, dict) else None
        reason = error.get("message") if isinstance(error, dict) else None
        if not isinstance(reason, str) or not reason.isprintable() or len(reason) > 220:
            reason = f"Transfer unavailable (HTTP {code})."
        raise RuntimeError(reason + (advice if code >= 500 else ""))
    allowed = {"quoted", "ready"} if query["action"] == "quote-copy" else {"held", "released", "posted"}
    try:
        for field in ("job", "turn"):
            if not isinstance(row[field], str) or str(UUID(row[field])) != row[field]:
                raise ValueError()
    except (KeyError, ValueError, TypeError):
        raise RuntimeError("Invalid transfer identity." + advice) from None
    if (row.get("thread") != str(thread) or row.get("status") not in allowed
            or not re.fullmatch(r"qwen4-[a-z0-9-]+-gpu", str(row.get("source")))
            or not re.fullmatch(r"qwen4-[a-z0-9-]+-cpu", str(row.get("target")))
            or row["source"][:-3] == row["target"][:-3]
            or target and row["target"] != query["target"]
            or "job" in query and row["job"] != query["job"]
            or any(type(row.get(k)) is not int for k in ("payload_bytes","tokens","transfer_cc","charged_cc"))
            or not 4 <= row["tokens"] <= 400000 or not 0 < row["payload_bytes"] <= 8192 << 20
            or row["transfer_cc"] != (0 if row["status"] == "ready" else (row["payload_bytes"] + 1048575)//1048576)
            or row["charged_cc"] != (row["transfer_cc"] if row["status"] == "posted" else 0)
            or max_cc is not None and row["transfer_cc"] > max_cc):
        raise RuntimeError("Unverified transfer receipt." + advice)
    if row["status"] == "quoted":
        if type(row.get("expires")) is not int or not re.fullmatch("[0-9a-f]{64}", str(row.get("quote"))):
            raise RuntimeError("Invalid transfer quote.")
        row["confirm"] = f"{row['job']}.{row['expires']}.{row.pop('quote')}"
    return row


def copy_summary(row):
    tid, status = row["thread"], row["status"]
    host = row["target"].removeprefix("qwen4-").removesuffix("-cpu")
    desc = (f"{row['source']} → {row['target']} · {row['tokens']:,} tokens · "
            f"{row['payload_bytes'] / 1048576:,.2f} MiB")
    cc = row["transfer_cc"]
    check = f"qcodex copy {tid} --status {row['job']}"
    if status == "quoted":
        return (f"{desc}\nCopy costs {cc:,} CC. The original stays. Preparation and answers cost extra.\n"
                f"Quote only. To authorize this copy within five minutes, run\n"
                f"qcodex copy {tid} --to {host} --max-cc {cc} --confirm {row['confirm']}\n"
                f"Check the receipt with {check}")
    if status == "held":
        return f"{desc}\nPending verification · {cc:,} CC held. Check again with {check}"
    if status == "released":
        return f"{desc}\nTransfer failed. Hold released · 0 CC. Request a new quote before retrying."
    text = f"Verified transfer receipt · {cc:,} CC" if status == "posted" else "Already present · 0 new CC"
    return (f"{desc}\n{text}. Temporary copies can expire.\n"
            f"Open the chat on this Surface with qtree --root {tid} --cpu {host} and press c. "
            "The chat history must be available locally.")


def chat_cache(thread, action="status", confirm="", *, target=None):
    query = dict(thread=str(thread), action=action, confirm=confirm)
    if target:
        query["target"] = target
    status, result = http_json(BASE + "/chat-cache", get_key(), query, timeout=12)
    if action == "quote-cpu" and status != 200:
        raise RuntimeError(f"No eligible automatic GPU checkpoint for preparation (HTTP {status}).")
    if status == 409:
        raise RuntimeError("Cache changed, busy or preview expired. Retry /cache clear.")
    if status != 200 or (result.get("thread"), result.get("action")) != (str(thread), action):
        raise RuntimeError("Cannot verify the disk cache. Check /cache before retrying.")
    return result


def cache_summary(row, *, tui=False, tip=False):
    def size(count):
        return f"{count / (1024**2):,.1f} MiB"

    def worker(name):
        if not re.fullmatch(r"qwen4-[a-z0-9-]+-(?:cpu|gpu)", name):
            raise ValueError("Invalid worker")
        return name.removeprefix("qwen4-").replace("-gpu", " GPU").replace("-cpu", " CPU")

    named = [c for c in row["copies"] if c["kind"] == "named"]
    temp = [c for c in row["copies"] if c["kind"] == "automatic"]
    if tip:
        if named:
            return "Saved to disk · " + ", ".join(worker(c["worker"]) for c in named) + " · eligible for eviction"
        if row["unavailable"] or row["busy"]:
            return "Chat saved · disk copy unverified. Check /cache."
        return "Chat saved only · no managed tip copy confirmed."
    if row["action"] == "clear":
        if row["incomplete"]:
            return "Could not verify every removal. Check /cache before retrying."
        return (f"Cleared {size(row['removed_bytes'])} of temporary disk copies. Chat and named tips kept.\n"
                "The next reply can rebuild from available history and may cost more CC.")
    if row.get("confirm"):
        code = row["confirm"]
        if not re.fullmatch("[0-9a-f]{12}", code):
            raise ValueError("Invalid cache preview")
        estimate = " · ".join(f"{worker(c['worker'])} ≈ {c['cold_input_cc']:,} CC"
                              for c in temp if c["cold_input_cc"] is not None)
        count = "1 temporary copy" if len(temp) == 1 else f"{len(temp)} temporary copies"
        prompt = (f"{count} ({size(sum(c['bytes'] for c in temp))}). "
                  "Your chat and named tips stay. Storage is free. "
                  "A later reply may need to reread the chat.")
        if estimate:
            prompt += " Estimated cost to reread those tokens — " + estimate + "."
        if tui:
            return code + "\n" + prompt
        return prompt + f"\nConfirm with qcodex cache clear --thread {row['thread']} --confirm {code}"
    lines = ["This chat · managed disk copies · 0 CC/day"]
    for c in named + temp:
        label = "Named tip" if c["kind"] == "named" else "Temporary"
        if c.get("transferred"):
            label = "Temporary LAN copy"
        lines.append(f"{worker(c['worker'])} · {label} · {size(c['bytes'])}")
    if not row["copies"]:
        lines.append("No verified disk copies.")
    if row["unsupported"]:
        lines.append("Unmanaged here · " + ", ".join(map(worker, row["unsupported"])))
    if row["unavailable"]:
        lines.append("Could not check · " + ", ".join(map(worker, row["unavailable"])))
    if row["busy"]:
        lines.append("Wait for this chat to finish before clearing.")
    if row["action"] == "preview" and not temp:
        lines.append("No verified temporary copies to clear.")
    if row["action"] == "status" and temp:
        for ram in ([row["cpu_ram"]] if row.get("cpu_ram") else []) + row.get("replica_ram", []):
            missing = "unknown" if ram["checked"] < ram["total"] else "cold"
            def state(name):
                return f"{ram[name]:,} tokens" if ram[name] else missing
            lines.append(f"{worker(ram['worker'])} RAM · parent {state('parent')} · "
                         f"/btw {state('btw')} · qtree branch {state('branch')}")
            if missing == "unknown":
                lines.append(f"Checked {ram['checked']} of {ram['total']} CPU workers. Others busy or unavailable.")
            if ram["branch"] or ram["btw"]:
                lines.append("Reuse depends on matching instructions and workspace settings.")
        lines.append("Use /cache clear to review removal.")
        if row.get("thread"):
            lines.append(f"For a free CPU preparation quote, run qcodex prepare-cpu {UUID(str(row['thread']))}")
    lines.append("Copies may expire. Engine memory is managed separately.")
    return "\n".join(lines)


def usage_assessment(receipt: dict) -> dict:
    """Keep optional review details separate from actual settled credit."""
    fields = ("assessments", "assessed_cc", "unknown", "waivers", "assessment_reviews")
    if not any(key in receipt for key in fields):
        return {}
    if any(type(receipt.get(key)) is not int or receipt[key] < 0 for key in fields):
        raise ValueError("Incomplete usage assessment.")
    if not (0 < receipt["assessments"] <= receipt["requests"]
            and max(receipt["waivers"], receipt["assessment_reviews"]) <= receipt["assessments"]):
        raise ValueError("Inconsistent usage assessment.")
    return {key: receipt[key] for key in fields}


def assessment_note(receipt: dict) -> str:
    try:
        details = usage_assessment(receipt)
    except ValueError:
        return "\nIncomplete assessment details. Check the original receipt."
    if not details:
        return ""
    return (f"\nAssessed requests {details['assessments']:,} · waived {details['waivers']:,} · "
            f"marked for review {details['assessment_reviews']:,} · unknown tokens {details['unknown']:,}")


def turn_summary(receipt: dict) -> str:
    workers = ", ".join(name.removeprefix("qwen4-").replace("-cpu", " CPU").replace("-gpu", " GPU")
                        for name in receipt["workers"])
    if receipt["pending"]:
        return f"{workers} · Waiting for {receipt['pending']} of {receipt['requests']} requests to settle"
    reused = sum(receipt[k] for k in ("resident", "host_ram", "local_disk"))
    total = reused + receipt["evaluated"]
    percent = f"{100 * reused / total:.2f}%" if total else "n/a"
    return (f"{workers} · {receipt['elapsed_ms'] / 1000:.2f}s · {receipt['cc']:,} CC · {percent} cache reuse\n"
            f"Input {total:,} · resident {receipt['resident']:,} · RAM {receipt['host_ram']:,} · "
            f"disk {receipt['local_disk']:,}\n"
            f"Newly evaluated {receipt['evaluated']:,} · generated {receipt['accepted']:,}"
            + assessment_note(receipt))


def turn_usage(thread: UUID, turn: UUID, summary: bool):
    token = get_key()
    url = f"{BASE}/goal-usage?scope=turn&thread={thread}&turn={turn}"
    for attempt in range(5 if summary else 1):
        status, receipt = http_json(url, token, timeout=4)
        if status == 200:
            if (receipt.get("scope"), receipt.get("thread"), receipt.get("turn")) != ("turn", str(thread), str(turn)):
                raise RuntimeError("Unexpected turn receipt identity.")
            if not summary or not receipt["pending"] or attempt == 4:
                return receipt
        elif status not in (404, 502, 503, 504) or not summary or attempt == 4:
            raise RuntimeError(f"Turn receipt unavailable (HTTP {status}).")
        time.sleep(0.5)


PREPARATION_POLL_SECONDS = 15


def send_preparation(payload, headers, child, order):
    """Post once. If the idle connection stalls, check only the exact paid order."""
    token = get_key()
    replies = queue.Queue(maxsize=1)

    def post():
        try:
            replies.put(http_json(BASE + "/chat/completions", token, payload, timeout=915,
                                  extra_headers=headers))
        except (OSError, ValueError, http.client.HTTPException):
            replies.put((0, {}))
        except Exception as exc:
            replies.put(exc)

    deadline = time.monotonic() + 915
    # No executor shutdown wait on a stalled connection after settlement.
    threading.Thread(target=post, daemon=True).start()
    disconnected = False
    while time.monotonic() < deadline:
        try:
            reply = replies.get(timeout=min(PREPARATION_POLL_SECONDS, max(0, deadline - time.monotonic())))
        except queue.Empty:
            pass
        else:
            if isinstance(reply, Exception):
                raise reply
            status, body = reply
            if status and status < 500:
                return status, body, None
            disconnected = True

        try:
            receipt = turn_usage(child, order, False)
        except (OSError, RuntimeError, ValueError, http.client.HTTPException):
            if disconnected:
                break
            continue
        if receipt["pending"]:
            continue
        if receipt.get("completed") == 1:
            return None, None, receipt
        # A normal duplicate is reported by the POST as HTTP 409. A zero
        # charge by itself cannot prove that another job prepared the worker.
        if disconnected:
            break

    raise RuntimeError(f"Preparation unconfirmed. Check qcodex turn-usage --thread {child} --turn {order} before retrying.")


def cpu_preparation(thread: UUID, turn: UUID | None, max_cc: int | None, *, target=None, job=None, expected=None) -> dict:
    """Quote by default. Only a caller-supplied limit can start a metered prefill."""
    if max_cc is not None and not 1 <= max_cc <= 2400000:
        raise RuntimeError("Choose a positive limit up to 2,400,000 CC.")
    if target is not None and (not re.fullmatch("qwen4-[a-z0-9-]+-cpu", target) or max_cc is not None):
        raise RuntimeError("Use qtree warm --branch --cpu HOST to authorize a remote branch preparation.")
    row = chat_cache(thread, "quote-cpu", target=target) if target else chat_cache(thread, "quote-cpu")
    if target and row["model"] != target:
        raise RuntimeError("Wrong target in CPU quote.")
    if (turn is not None and row["turn"] != str(turn)):
        raise RuntimeError("The selected turn is no longer the latest GPU turn.")
    if (not re.fullmatch(r"qwen4-[a-z0-9-]+-cpu", row["model"])
            or any(type(row[k]) is not int or row[k] < 0 for k in
                   ("saved_tokens", "new_tokens", "ram_cc", "disk_cc", "hold_cc"))
            or not 0 < row["ram_cc"] <= row["disk_cc"] <= row["hold_cc"]):
        raise RuntimeError("Invalid CPU preparation quote.")
    quote = row.pop("quote")
    if max_cc is None:
        return row
    if row["hold_cc"] > max_cc:
        raise RuntimeError(f"The temporary hold of {row['hold_cc']:,} CC exceeds your limit. No request sent.")
    if expected and (quote != expected or not job):
        raise RuntimeError("The checkpoint changed. Request a new preparation quote.")
    child, order = job or uuid4(), uuid4()
    payload = dict(model=row["model"], max_tokens=1, temperature=0,
                   messages=[dict(role="user", content="Prepare Qcodex CPU side instructions.")],
                   qcodex_prepare=dict(thread=str(thread), turn=row["turn"], quote=quote, max_cc=max_cc))
    headers = {"X-WebOS-QCodex-Thread": str(child), "X-WebOS-QCodex-Turn": str(order),
               "X-WebOS-QCodex-Fork-Parent": str(thread), "Idempotency-Key": f"prepare-{order}"}
    status, result, receipt = send_preparation(payload, headers, child, order)
    if receipt is None:
        if status != 200:
            err = result.get("error", {})
            if status == 409 and isinstance(err, dict) and err.get("code") == "already_prepared":
                return dict(row, action="already-prepared", charged_cc=0)
            raise RuntimeError(f"CPU preparation was not confirmed (HTTP {status}). Check the latest GPU turn.")
        usage = result.get("usage", {})
        if (usage.get("completion_tokens") != 0 or usage.get("prompt_tokens") !=
                row["saved_tokens"] + row["new_tokens"]):
            raise RuntimeError("Unexpected preparation usage.")
        receipt = turn_usage(child, order, True)
    if (receipt["pending"] or receipt["requests"] != 1 or receipt["workers"] != [row["model"]]
            or receipt["accepted"] or receipt["evaluated"] != row["new_tokens"]
            or receipt["host_ram"] + receipt["local_disk"] != row["saved_tokens"]
            or receipt.get("completed", 1) != 1 or receipt.get("resident", 0)
            or not row["ram_cc"] <= receipt["cc"] <= min(row["disk_cc"], max_cc)):
        raise RuntimeError(f"Unverified CPU preparation receipt for thread {child} and turn {order}.")
    return dict(row, action="prepared", charged_cc=receipt["cc"], receipt=receipt)


def preparation_summary(row: dict) -> str:
    worker = row["model"]
    if row["action"] == "already-prepared":
        return f"{worker} already has this side prefix in RAM. No additional charge."
    if row["action"] == "prepared":
        return "Prepared for /btw --cpu until eviction or a changed parent.\n" + turn_summary(row["receipt"])
    return (f"{worker} · {row['saved_tokens']:,} saved tokens · {row['new_tokens']:,} side instructions\n"
            f"Preparation from RAM {row['ram_cc']:,} CC · from disk {row['disk_cc']:,} CC · "
            f"temporary hold {row['hold_cc']:,} CC\n"
            f"Quote only. To prepare this turn, run qcodex prepare-cpu {row['thread']} "
            f"--turn {row['turn']} --max-cc {row['hold_cc']}")


def structured(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(
        prog="qcodex structured",
        description="One validated answer using the selected worker. Credit is reserved as for regular chat.",
    )
    parser.add_argument("-m", "--model", required=True)
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--grammar-file", type=Path, help="UTF-8 GBNF with a root rule")
    group.add_argument(
        "--json-schema", type=Path, help="UTF-8 inline closed object JSON Schema"
    )
    group.add_argument("--json-object", action="store_true")
    parser.add_argument("--output-tokens", type=int)
    parser.add_argument("--max-cc", type=int)
    parser.add_argument("prompt", help="Prompt text or - for stdin")
    args = parser.parse_args(argv)
    prompt = sys.stdin.read() if args.prompt == "-" else args.prompt
    if not prompt.strip():
        parser.error("Supply a prompt")
    payload = {"messages": [{"role": "user", "content": prompt}]}
    if args.output_tokens is not None:
        if not 1 <= args.output_tokens <= 400000:
            parser.error("Output must fit the context")
        payload["max_tokens"] = args.output_tokens
    if args.max_cc is not None:
        if args.max_cc < 1:
            parser.error("Use a positive credit ceiling")
        payload["webos_max_cc"] = args.max_cc
    file = args.grammar_file or args.json_schema
    if file:
        if file.stat().st_size > 16384:
            parser.error("Constraint exceeds 16 KiB")
        source = file.read_text(encoding="utf-8")
        if args.grammar_file:
            payload["grammar"] = source
        else:
            payload["response_format"] = {
                "type": "json_schema",
                "json_schema": {
                    "name": "response",
                    "strict": True,
                    "schema": json.loads(source),
                },
            }
    else:
        payload["response_format"] = {"type": "json_object"}
    key = get_key()
    registry = load_registry(discovery(key))
    payload["model"] = resolve_model(args.model, registry)
    status, result = http_json(BASE + "/chat/completions", key, payload, timeout=800000)
    if status != 200:
        err = result.get("error") if isinstance(result, dict) else None
        detail = err.get("message") if isinstance(err, dict) else None
        raise RuntimeError(detail or f"Structured request failed (HTTP {status})")
    choices = result.get("choices") if isinstance(result, dict) else None
    if (
        not isinstance(choices, list)
        or len(choices) != 1
        or not isinstance(choices[0], dict)
    ):
        raise RuntimeError(
            "Chat Completions must return exactly one structured choice."
        )
    choice = choices[0]
    message = choice.get("message")
    text = message.get("content") if isinstance(message, dict) else None
    if (
        choice.get("finish_reason") != "stop"
        or not isinstance(text, str)
        or message.get("tool_calls")
    ):
        raise RuntimeError(
            "Chat Completions returned an incomplete structured message."
        )
    if not args.grammar_file and not isinstance(json.loads(text), dict):
        raise RuntimeError("Expected a JSON object")
    sys.stdout.write(text)
    return 0


def workflow_program(args):
    """Only an installed user entry point can opt interactive launches into Workflows."""
    if os.environ.get("QCODEX_WORKFLOWS") == "off":
        return None
    path = Path(os.environ.get("QCODEX_WORKFLOWS_BIN") or Path.home() / ".local/bin/workflows")
    if not path.is_absolute() or not path.is_file() or not os.access(path, os.X_OK):
        return None
    if any(a.startswith("mcp_servers.workflows=") for a in args):
        return None
    # Internal app servers, CLI helpers and scripted exec sessions stay independent.
    if any(a in ("app-server", "app-server-proxy", "mcp-server", "mcp", "exec", "e",
                 "features", "login", "logout", "debug", "completion", "doctor", "update",
                 "sandbox", "review", "daemon", "--help", "-h", "--version", "-V") for a in args):
        return None
    return path


def open_workflows(path, args, graph=None):
    os.environ["QCODEX_WORKFLOWS"] = "off"
    os.environ["WORKFLOWS_QCODEX_ENTRY"] = str(ROOT / "qcodex.py")
    options = ["--graph", graph] if graph else []
    os.execv(path, [str(path), "qcodex", *options, "--", *args])


def main(argv: list[str] | None = None) -> int:
    args = sys.argv[1:] if argv is None else argv
    if args and args[0] == "--graph":
        if len(args) < 2 or not args[1]:
            raise RuntimeError("Use qcodex --graph NAME followed by model and client options.")
        path = workflow_program([])
        if not path:
            raise RuntimeError("Install Workflows or set QCODEX_WORKFLOWS_BIN for named graphs.")
        open_workflows(path, args[2:], args[1])
    if args == ["--workflow-turn"]:
        from workflow_turn import main as workflow_turn
        return workflow_turn(sys.modules[__name__])
    if args and args[0] == "continue-reply":
        import continue_reply
        return continue_reply.main(sys.modules[__name__], args[1:])
    if args and args[0] == "structured":
        return structured(args[1:])
    if args == ["team-api"]:
        from fleet_ui import team_api
        print(json.dumps(team_api(json.load(sys.stdin))))
        return 0
    if args == ["fleet-ui"]:
        from fleet_ui import serve
        return serve()
    if args == ["_provider-token"]:
        if sys.stdout.isatty():
            raise RuntimeError("The credential helper requires a pipe.")
        print(read_key_file(key_path()))
        return 0
    if args == ["--version"]:
        print(f"qcodex {VERSION}")
        return 0
    if args in (["--help"], ["-h"]):
        print(help_text())
        return 0
    use_catalog = not args or args[0] not in ("cache","turn-usage","goal-usage","key","copy","prepare-cpu")
    registry = load_registry(discovery(read_key_file(key_path())) if use_catalog and key_path().exists() else None)
    if args and args[0] == "copy":
        parser = argparse.ArgumentParser(prog="qcodex copy")
        parser.add_argument("thread", type=UUID)
        mode = parser.add_mutually_exclusive_group(required=True)
        mode.add_argument("--to", help="destination machine, for example r730")
        mode.add_argument("--status", type=UUID, help="check the transfer job ID")
        parser.add_argument("--max-cc", type=int)
        parser.add_argument("--confirm")
        parser.add_argument("--json", action="store_true")
        opt = parser.parse_args(args[1:])
        row = copy_request(opt.thread, opt.to, confirm=opt.confirm, max_cc=opt.max_cc, job=opt.status)
        print(json.dumps(row) if opt.json else copy_summary(row))
        return 0 if row["status"] not in ("released","held") else 1
    if args and args[0] == "prepare-cpu":
        parser = argparse.ArgumentParser(prog="qcodex prepare-cpu")
        parser.add_argument("thread", type=UUID)
        parser.add_argument("--turn", type=UUID)
        parser.add_argument("--target", help=argparse.SUPPRESS)
        parser.add_argument("--max-cc", type=int, help="start preparation within this limit, including the hold")
        parser.add_argument("--json", action="store_true")
        options = parser.parse_args(args[1:])
        if options.target and not options.json:
            parser.error("Use qtree warm --branch --cpu HOST for a copied checkpoint.")
        result = cpu_preparation(options.thread, options.turn, options.max_cc, target=options.target)
        print(json.dumps(result) if options.json else preparation_summary(result))
        return 0
    if args and args[0] == "cache":
        parser = argparse.ArgumentParser(prog="qcodex cache")
        parser.add_argument("operation", nargs="?", choices=["clear"])
        parser.add_argument("--thread", type=UUID, required=True)
        parser.add_argument("--summary", action="store_true")
        parser.add_argument("--tui", action="store_true", help=argparse.SUPPRESS)
        parser.add_argument("--confirm", default="")
        options = parser.parse_args(args[1:])
        if options.confirm and (not options.operation or not re.fullmatch("[a-f0-9]{12}", options.confirm)):
            parser.error("Use the current confirmation from the clear preview.")
        action = "clear" if options.confirm else "preview" if options.operation else "status"
        try:
            row = chat_cache(options.thread, action, options.confirm)
        except RuntimeError as exc:
            if not options.summary:
                raise
            print(str(exc))
            return 0
        print(cache_summary(row, tui=options.tui) if options.summary else json.dumps(row))
        return 0
    if args and args[0] == "turn-usage":
        parser = argparse.ArgumentParser(prog="qcodex turn-usage")
        parser.add_argument("--thread", type=UUID, required=True)
        parser.add_argument("--turn", type=UUID, required=True)
        parser.add_argument("--summary", action="store_true")
        parser.add_argument("--saved-tip", action="store_true")
        options = parser.parse_args(args[1:])
        receipt = turn_usage(options.thread, options.turn, options.summary)
        print(turn_summary(receipt) if options.summary else json.dumps(receipt))
        if options.summary and options.saved_tip:
            try:
                print(cache_summary(chat_cache(options.thread), tip=True))
            except (OSError, RuntimeError, ValueError):
                print("Chat saved · disk copy unverified. Check /cache.")
        return 0
    if args and args[0] == "goal-usage":
        parser = argparse.ArgumentParser(prog="qcodex goal-usage")
        lookup = parser.add_mutually_exclusive_group(required=True)
        lookup.add_argument("--goal", type=UUID)
        lookup.add_argument("--thread", type=UUID)
        parser.add_argument("--turn", type=UUID)
        parser.add_argument("--summary", action="store_true")
        options = parser.parse_args(args[1:])
        if bool(options.thread) != bool(options.turn):
            parser.error("--thread and --turn must be supplied together")
        query = f"goal={options.goal}" if options.goal else f"thread={options.thread}&turn={options.turn}"
        token = get_key()
        for attempt in range(5 if options.summary else 1):
            status, receipt = http_json(f"{BASE}/goal-usage?{query}", token, timeout=4)
            if status != 200:
                raise RuntimeError(f"Goal receipt unavailable (HTTP {status}).")
            if (not isinstance(receipt, dict)
                    or (options.goal and receipt.get("goal") != str(options.goal))):
                raise RuntimeError("Unexpected goal receipt identity.")
            if not options.summary or not receipt["pending"] or attempt == 4:
                break
            time.sleep(0.5)
        if options.summary:
            text = (f"Goal usage · {receipt['cc']:,} CC settled · {receipt['requests']:,} requests\n"
                    f"Input tokens · {receipt['resident']:,} already on the processor · "
                    f"{receipt['host_ram']:,} restored from RAM · {receipt['local_disk']:,} from disk · "
                    f"{receipt['evaluated']:,} read\nOutput · {receipt['accepted']:,} accepted tokens")
            if receipt["pending"]:
                text += f"\n{receipt['pending']} requests still awaiting settlement."
            print(text + assessment_note(receipt))
        else:
            print(json.dumps(receipt))
        return 0
    if args and args[0] == "tip-queue":
        parser = argparse.ArgumentParser(prog="qcodex tip-queue")
        parser.add_argument("--watch", action="store_true", help="print each change until Ctrl+C")
        parser.add_argument("--json", action="store_true", help="print a JSON object for each snapshot")
        options = parser.parse_args(args[1:])
        return tip_queue(options.watch, options.json)
    if args and args[0] == "placement":
        parser = argparse.ArgumentParser(prog="qcodex placement")
        parser.add_argument("thread", type=UUID)
        parser.add_argument("--turn", type=UUID)
        parser.add_argument("--processor", choices=("cpu", "gpu"))
        options = parser.parse_args(args[1:])
        url = f"{BASE}/worker-placement?thread={options.thread}"
        if options.turn:
            url += f"&turn={options.turn}"
        status, row = http_json(url, get_key(), timeout=5)
        if status != 200:
            raise RuntimeError(f"No verified placement for this conversation (HTTP {status}).")
        if options.processor:
            target = row.get(options.processor)
            if not target or resolve_model(target, registry) != target:
                raise RuntimeError(f"No {options.processor.upper()} worker for this host.")
            print(target)
        else:
            print(json.dumps(row))
        return 0
    if args and args[0] == "models":
        parser = argparse.ArgumentParser(prog="qcodex models")
        parser.add_argument("--json", action="store_true")
        options = parser.parse_args(args[1:])
        models = enabled_models(registry["models"])
        if options.json:
            print(json.dumps([{"id": m["id"], "label": m["label"], "alias": m["alias"],
                               "worker_group": m.get("worker_group")} for m in models]))
            return 0
        selected = load_settings(registry)["default_model"]
        for model in models:
            print(f"{'*' if model['id'] == selected else ' '} {model['id']:26} {model['description']}")
        return 0
    if args and args[0] == "probe-thinking":
        from thinking_probe import main as probe_main
        return probe_main(args[1:])
    if args and args[0] == "thinking":
        if len(args) > 2:
            raise RuntimeError("Usage: qcodex thinking [MODEL]")
        selected = resolve_model(args[1], registry) if len(args) == 2 else None
        for model in resolved_models(registry, load_settings(registry)):
            if selected and model["id"] != selected:
                continue
            print(f"\n{model['alias']}: {model['id']}\n  {model['thinking']['evidence']}")
            print("  Current: " + thinking.encode(*thinking.effective(model)))
            for choice in thinking.selectors(model):
                print(f"  {choice['effort']:18} {choice['description']}")
            if model['thinking'].get('budget_range'):
                print("  ANY integer -1..32768 is supported by --reasoning-budget (not just picker shortcuts).")
            else:
                print("  No separate numeric reasoning-budget control documented for this endpoint.")
        return 0
    if args and args[0] == "settings":
        if len(args) > 2:
            raise RuntimeError("Usage: qcodex settings [MODEL]")
        display_settings(registry, resolve_model(args[1], registry) if len(args) == 2 else None)
        return 0
    if args and args[0] == "configure":
        if len(args) < 2:
            raise RuntimeError("Usage: qcodex configure MODEL --compact-at N | --output-tokens provider|N | --reset")
        selected = resolve_model(args[1], registry)
        if args[2:] == ["--reset"]:
            configure_model(registry, selected, {}, reset=True)
            return 0
        values, extra = parse_launch(args[2:])
        if extra or values.get("model") is not None or any(a.split("=")[0] == "--timeout" for a in args[2:]):
            raise RuntimeError("configure accepts per-model resource and thinking options; put --timeout on a launch instead")
        changes = {k: values[k] for k in POLICY_FIELDS if k in values}
        if not changes:
            display_settings(registry, selected)
        else:
            configure_model(registry, selected, changes)
        return 0
    if args and args[0] == "default":
        if len(args) != 2:
            raise RuntimeError("Usage: qcodex default MODEL_OR_ALIAS")
        set_default(args[1], registry)
        return 0
    if args and args[0] == "key":
        parser = argparse.ArgumentParser(prog="qcodex key")
        parser.add_argument("--replace", action="store_true", help="prompt for a new key")
        get_key(verify=True, replace=parser.parse_args(args[1:]).replace)
        print("WebOS accepted the key and listed every configured model.")
        return 0
    if args and args[0] == "doctor":
        parser = argparse.ArgumentParser(prog="qcodex doctor")
        mode = parser.add_mutually_exclusive_group()
        mode.add_argument("--live", action="store_true")
        mode.add_argument("--compaction", action="store_true")
        parser.add_argument("-m", "--model")
        opt = parser.parse_args(args[1:])
        if opt.live:
            settings = load_settings(registry)
            selected = resolve_model(opt.model or settings["default_model"], registry)
            return live_probe(selected, TIMEOUT)
        return doctor(registry, compaction=opt.compaction)
    values, forwarded = parse_launch(args)
    if path := workflow_program(forwarded):
        open_workflows(path, args)
    settings = load_settings(registry)
    selected = resolve_model(values["model"] or settings["default_model"], registry)
    changes = {k: values[k] for k in POLICY_FIELDS if k in values}
    models = resolved_models(registry, settings, selected, changes)
    return launch(registry, selected, forwarded, models, values["timeout"])


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except KeyboardInterrupt:
        raise SystemExit(130)
    except (RuntimeError, OSError, ValueError, subprocess.SubprocessError) as exc:
        say(f"qcodex: {exc}")
        raise SystemExit(1)
