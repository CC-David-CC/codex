"""Pure per-model thinking policy, shared by launcher, LiteLLM hook and probes.

The transport boundary encodes (mode, budget) as mode@integer for Codex's
model-defined effort strings. No inference protocol or provider retry code lives here.
"""
from __future__ import annotations
import copy

CONTROL_KEYS = frozenset({'reasoning_effort', 'reasoning_budget', 'chat_template_kwargs'})


def normalize_mode(mode: str) -> str:
    if not isinstance(mode, str):
        raise ValueError('Thinking mode must be a string')
    return {'off': 'none', 'default': 'provider'}.get(mode.strip().lower(), mode.strip().lower())


def validate(model: dict, mode: str = 'provider', budget: int | None = None) -> tuple[str, int | None]:
    mode = normalize_mode(mode)
    spec = model['thinking']
    if mode not in ['provider', *spec['modes']]:
        raise ValueError(f"{model['alias']}: thinking choices are provider, {', '.join(spec['modes'])}; got {mode!r}")
    if budget is not None:
        bounds = spec.get('budget_range')
        if not bounds:
            raise ValueError(f"{model['alias']}: no documented separate numeric reasoning budget; "
                             'use its actual thinking modes. max_tokens is NOT a reasoning budget.')
        if type(budget) is not int or not bounds[0] <= budget <= bounds[1]:
            raise ValueError(f"{model['alias']}: budget must be an integer {bounds[0]}..{bounds[1]} or provider")
        if mode == 'none':
            raise ValueError('Thinking off and a reasoning budget conflict; use --reasoning-budget provider when turning thinking off.')
    return mode, budget


def encode(mode: str, budget: int | None) -> str:
    return mode if budget is None else f'{mode}@{budget}'


def decode(model: dict, selector: str) -> tuple[str, int | None]:
    mode, sep, value = selector.partition('@')
    if sep:
        try:
            budget = int(value)
        except ValueError:
            raise ValueError('A budget selector must contain an integer after @') from None
        if str(budget) != value:
            raise ValueError('Use a canonical integer budget in Codex effort values')
    else:
        budget = None
    return validate(model, mode, budget)


def effective(model: dict) -> tuple[str, int | None]:
    return validate(model, model.get('thinking_mode', 'provider'), model.get('reasoning_budget'))


def parameters(model: dict, selector: str | None = None) -> dict:
    """WebOS Chat Completions fields for the selected reasoning policy."""
    mode, budget = decode(model, selector) if selector is not None else effective(model)
    spec = model['thinking']
    params = {}
    if mode != 'provider':
        params = copy.deepcopy(spec['modes'][mode]['parameters'])
    if budget is not None:
        params['reasoning_budget'] = budget
    return params


def selectors(model: dict) -> list[dict]:
    """The small native picker plus exact saved numeric value, without fake scales."""
    spec = model['thinking']
    result = [{'effort': 'provider', 'description': 'Provider defaults; send no thinking-mode or reasoning-budget override.'}]
    for mode, entry in spec['modes'].items():
        result.append({'effort': mode, 'description': entry['description']})
    if spec.get('budget_range'):
        # These are labeled numeric shortcuts, NOT equivalent to low/medium/high.
        mode = spec['budget_mode']
        for budget in (0, 4096, 8192, 16384, 32768, -1):
            label = 'no separate reasoning-budget enforcement; total output still bounded' if budget == -1 else f'{budget:,} reasoning tokens; total output is separate'
            result.append({'effort': encode(mode, budget), 'description': f'{mode}: {label}.'})
    mode, budget = effective(model)
    chosen = encode(mode, budget)
    if chosen not in {r['effort'] for r in result}:
        result.append({'effort': chosen, 'description': f'Saved exact setting: mode={mode}, budget={budget}.'})
    return result


def rewrite_request(data: dict, models: dict[str, dict]) -> dict:
    """Modify only controls at the authenticated LiteLLM request boundary.

    Never edit prompt/history/tools, replace a model, alter output/context,
    implement fallbacks, or silently drop a conflicting thinking control.
    """
    result = dict(data)
    model_id = data.get('model', '')
    if model_id.startswith('custom_openai/'):
        model_id = model_id[len('custom_openai/'):]
    if model_id not in models:
        raise ValueError('Unknown Qcodex model at thinking-policy boundary')
    model = models[model_id]
    reasoning = result.pop('reasoning', None)
    selector = None
    if reasoning is not None:
        if isinstance(reasoning, str):
            selector = reasoning
        elif isinstance(reasoning, dict):
            unsupported = set(reasoning) - {'effort', 'summary'}
            if unsupported:
                raise ValueError(f'Unsupported Responses reasoning controls: {sorted(unsupported)}')
            selector = reasoning.get('effort')
            if reasoning.get('summary') not in (None, 'none'):
                raise ValueError('Reasoning summaries are not implemented by this adapter; select summary=none')
        else:
            raise ValueError('reasoning must be an object or selector string')
    # Chat clients may also use the exact same policy selector.
    effort = result.pop('reasoning_effort', None)
    if effort is not None:
        if selector is not None and effort != selector:
            raise ValueError('Conflicting effort selections')
        selector = effort
    if selector is not None and not isinstance(selector, str):
        raise ValueError('reasoning.effort must be a string')
    for forbidden in ('reasoning_budget', 'chat_template_kwargs', 'thinking'):
        if forbidden in result:
            raise ValueError(f'Use the Qcodex thinking selector, not a second {forbidden} override')
    extra = result.get('extra_body') or {}
    if not isinstance(extra, dict):
        raise ValueError('extra_body must be an object')
    if CONTROL_KEYS & extra.keys():
        raise ValueError('Conflicting raw thinking controls in extra_body')
    extra = copy.deepcopy(extra)
    extra.update(parameters(model, selector))
    if extra:
        result['extra_body'] = extra
    else:
        result.pop('extra_body', None)
    return result
