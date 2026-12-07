"""Supported LiteLLM proxy hook. Only thinking controls are adapted here."""
from __future__ import annotations
import importlib.util
import json
from pathlib import Path
from fastapi import HTTPException
from litellm.integrations.custom_logger import CustomLogger

_spec = importlib.util.spec_from_file_location('_qcodex_thinking_policy', Path(__file__).with_name('thinking_policy.py'))
_policy = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_policy)


class WebOSThinkingHook(CustomLogger):
    def __init__(self):
        super().__init__()
        # This file is written by the launcher into a private per-session directory.
        # It contains model policies, never credentials or user conversation data.
        path = Path(__file__).with_name('thinking-models.json')
        self.models = {m['id']: m for m in json.loads(path.read_text())}

    async def async_pre_call_hook(self, user_api_key_dict, cache, data, call_type):
        if not ('input' in data or 'messages' in data):
            return data
        try:
            return _policy.rewrite_request(data, self.models)
        except (ValueError, TypeError, KeyError) as exc:
            # No retry, fallback, or unsupported-control stripping after a rejection.
            raise HTTPException(status_code=400, detail=str(exc)) from None


proxy_handler_instance = WebOSThinkingHook()
