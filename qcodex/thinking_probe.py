"""Explicit synthetic thinking diagnostic. No credential export, retries or tools."""
from __future__ import annotations
import argparse
from contextlib import nullcontext
from datetime import datetime, timezone
import json
from pathlib import Path
import queue
import threading
import time
import tempfile
from urllib import error, request
import uuid

import qcodex
import thinking_policy as thinking

PROMPT = 'Compute 127 * 83 + 19 * 31. Return only the final integer in your final answer.'
ANSWER = '11130'


def collect_stream(url: str, token: str, payload: dict, timeout: float, label: str) -> dict:
    """Wall-clock bounded observer; timeout cancels observation, not proven GPU work.

    Only synthetic content is requested. The observer counts reasoning characters,
    not tokens. No generated tool or code is ever executed.
    """
    events = queue.Queue(maxsize=256)
    stopped = threading.Event()
    started = time.monotonic()
    def put(item):
        while not stopped.is_set():
            try:
                events.put(item, timeout=.2)
                return
            except queue.Full:
                pass
    def worker():
        req = request.Request(url, data=json.dumps(payload).encode(),
                              headers={'Authorization': 'Bearer ' + token,
                                       'Content-Type': 'application/json', 'Accept': 'text/event-stream'})
        opener = qcodex.local_opener() if url.startswith('http://127.0.0.1:') else request.build_opener()
        try:
            with opener.open(req, timeout=timeout) as response:
                put(('headers', response.status, dict(response.headers)))
                if response.status != 200:
                    put(('error', response.read(8000).decode('utf-8', 'replace')))
                    return
                ctype = response.headers.get('Content-Type', '')
                if 'text/event-stream' not in ctype:
                    put(('json', json.loads(response.read(2_000_000))))
                    return
                buffer = []
                for raw in response:
                    if stopped.is_set():
                        return
                    line = raw.decode('utf-8', 'replace').rstrip('\r\n')
                    if not line:
                        if buffer:
                            text = '\n'.join(buffer)
                            buffer = []
                            if text == '[DONE]':
                                put(('done', None))
                                return
                            put(('json', json.loads(text)))
                    elif line.startswith('data:'):
                        buffer.append(line[5:].lstrip())
                if buffer and '\n'.join(buffer) != '[DONE]':
                    put(('json', json.loads('\n'.join(buffer))))
        except error.HTTPError as exc:
            put(('headers', exc.code, dict(exc.headers)))
            put(('error', exc.read(8000).decode('utf-8', 'replace')))
        except Exception as exc:
            put(('error', f'{type(exc).__name__}: {exc}'))
        finally:
            put(('eof', None))
    thread = threading.Thread(target=worker, daemon=True)
    thread.start()
    result = {'http_status': None, 'status': 'incomplete', 'first_reasoning_s': None,
              'first_answer_s': None, 'reasoning_chars': 0, 'summary_chars': 0,
              'answer': '', 'finish_reason': None, 'usage': None, 'response_model': None,
              'mode_honoring': 'not_established_by_one_request'}
    end = started + timeout
    last_progress = started
    last_event = None
    complete = False
    try:
        while True:
            now = time.monotonic()
            if now >= end:
                result['status'] = 'timeout'
                result['upstream_cancellation_confirmed'] = False
                break
            try:
                item = events.get(timeout=min(1, end-now))
            except queue.Empty:
                item = None
            elapsed = time.monotonic()-started
            if item:
                last_event = time.monotonic()
                kind = item[0]
                if kind == 'headers':
                    result['http_status'] = item[1]
                    # Only headers relevant to pacing; never request credentials.
                    result['retry_after'] = next((v for k,v in item[2].items() if k.lower()=='retry-after'),None)
                elif kind == 'error':
                    result['error'] = str(item[1]).replace(token, '[REDACTED]')[:8000]
                    result['status'] = 'request_failed'
                elif kind in ('done', 'eof'):
                    if result['status'] != 'request_failed':
                        result['status'] = 'completed' if complete else 'incomplete'
                    break
                elif kind == 'json':
                    packet = item[1]
                    if packet.get('error'):
                        result['error'] = json.dumps(packet['error']).replace(token, '[REDACTED]')[:8000]
                        result['status'] = 'request_failed'
                    if packet.get('model'):
                        result['response_model'] = packet['model']
                    reasoning = answer = summary = ''
                    for choice in packet.get('choices', []):
                        delta = choice.get('delta', choice.get('message', {})) or {}
                        reasoning += delta.get('reasoning_content') or delta.get('reasoning') or ''
                        answer += delta.get('content') or ''
                        if choice.get('finish_reason'):
                            result['finish_reason'] = choice['finish_reason']
                            complete = True
                    event_type = packet.get('type')
                    if event_type == 'response.output_text.delta':
                        answer = packet.get('delta', '')
                    elif event_type == 'response.reasoning_text.delta':
                        reasoning = packet.get('delta', '')
                    elif event_type == 'response.reasoning_summary_text.delta':
                        summary = packet.get('delta', '')
                    elif event_type in ('response.completed', 'response.incomplete', 'response.failed'):
                        full = packet.get('response', {})
                        complete = event_type == 'response.completed'
                        result['finish_reason'] = full.get('status')
                        result['usage'] = full.get('usage')
                        result['response_model'] = full.get('model', result['response_model'])
                        if not result['answer']:
                            result['answer'] = ''.join(c.get('text','') for o in full.get('output',[]) if o.get('type')=='message' for c in o.get('content',[]) if c.get('type')=='output_text')
                        if not complete:
                            result['error'] = str(full.get('error') or full.get('incomplete_details'))[:3000]
                    elif packet.get('object') == 'response':
                        complete = packet.get('status') == 'completed'
                        result['finish_reason'] = packet.get('status')
                        answer = ''.join(c.get('text','') for o in packet.get('output',[]) if o.get('type')=='message' for c in o.get('content',[]) if c.get('type')=='output_text')
                    if reasoning or summary:
                        if result['first_reasoning_s'] is None:
                            result['first_reasoning_s'] = round(elapsed,4)
                            print(f'  first exposed reasoning/summary at {elapsed:.2f}s', flush=True)
                        result['reasoning_chars'] += len(reasoning)
                        result['summary_chars'] += len(summary)
                    if answer:
                        if result['first_answer_s'] is None:
                            result['first_answer_s'] = round(elapsed,4)
                            print(f'  first answer at {elapsed:.2f}s', flush=True)
                        result['answer'] += answer
                    if packet.get('usage'):
                        result['usage'] = packet['usage']
            if time.monotonic()-last_progress >= 5:
                silence = 'no events yet' if last_event is None else f'{time.monotonic()-last_event:.1f}s since event'
                print(f'  {label}: {elapsed:.0f}s | reasoning chars={result["reasoning_chars"]} | '
                      f'summary chars={result["summary_chars"]} | answer chars={len(result["answer"])} | {silence}', flush=True)
                last_progress = time.monotonic()
    except KeyboardInterrupt:
        result['status'] = 'interrupted'
        result['upstream_cancellation_confirmed'] = False
    finally:
        stopped.set()
    if result['finish_reason'] == 'length':
        result['status'] = 'output_budget_exhausted'
    result['elapsed_s'] = round(time.monotonic()-started,4)
    result['expected_answer_matches'] = result['answer'].strip() == ANSWER
    return result


def case_selectors(model: dict, requested: list[str] | None, full: bool) -> list[str]:
    if requested:
        values = requested
    elif full:
        values = [entry['effort'] for entry in thinking.selectors(model)]
    else:
        # Default probe: endpoint default, lowest mode, strongest named mode.
        modes = list(model['thinking']['modes'])
        values = list(dict.fromkeys(['provider', modes[0], modes[-1]]))
    for value in values:
        thinking.decode(model, value)
    return values


def main(argv=None) -> int:
    p = argparse.ArgumentParser(prog='qcodex probe-thinking',
        description='Synthetic direct/bridge thinking probes. Explicit WebOS CC use; no retries. HTTP 200 does not prove that a control is honored.')
    p.add_argument('-m','--model', default=None)
    p.add_argument('--all-models', action='store_true')
    p.add_argument('--all-levels', action='store_true', help='Test every native mode and labeled numeric shortcut, not every integer')
    p.add_argument('--selector', action='append', help='Exact choice from qcodex thinking; repeat to select cases')
    p.add_argument('--through', choices=['direct','bridge','both'], default='both')
    p.add_argument('--max-requests', type=int, default=6)
    p.add_argument('--gap', type=float, default=2)
    p.add_argument('--timeout', type=float, default=600, help='Per-request observation deadline, seconds')
    p.add_argument('--out', type=Path, default=None, help='JSONL results; synthetic content only, no key')
    p.add_argument('--dry-run', action='store_true', help='Print cases and exact parameters; no key/network required')
    args = p.parse_args(argv)
    if args.model and args.all_models:
        p.error('Choose --model OR --all-models')
    if args.max_requests <= 0 or args.gap < 2 or args.timeout <= 0:
        p.error('max-requests and timeout must be positive; gap must be at least 2s')
    registry = qcodex.load_registry()
    settings = qcodex.load_settings(registry)
    models = qcodex.resolved_models(registry, settings)
    selected = None if args.all_models else qcodex.resolve_model(args.model or settings['default_model'],registry)
    routes = ['direct','bridge'] if args.through=='both' else [args.through]
    cases = [(m, selector, route) for m in models if selected is None or m['id']==selected
             for selector in case_selectors(m, args.selector,args.all_levels) for route in routes]
    scheduled = cases[:args.max_requests]
    print(f'{len(cases)} planned; at most {len(scheduled)} requests this invocation; {args.gap:g}s gap. No retries.')
    if args.dry_run:
        for m,sel,route in scheduled:
            print(f'{m["alias"]} {route} {sel}: {json.dumps(thinking.parameters(m,sel),sort_keys=True)}; output={m.get("output_tokens")}')
        return 0
    key = qcodex.get_key()
    output = args.out or (qcodex.data_dir() / 'probes' / (datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')+'-'+uuid.uuid4().hex[:8]+'.jsonl'))
    if args.out is None:
        qcodex.private_dir(output.parent)
    else:
        output.parent.mkdir(parents=True, exist_ok=True)
    if output.is_symlink():
        raise RuntimeError('Refusing a symlink results file')
    print(f'Results: {output.resolve()}', flush=True)
    with tempfile.TemporaryDirectory(prefix='qcodex-thinking-probe-') as tmp:
        needs_bridge = any(route=='bridge' for _,_,route in scheduled)
        venv = qcodex.bridge_venv()
        context = qcodex.bridge(models, key, Path(tmp), venv, int(args.timeout)) if needs_bridge else nullcontext(None)
        with context as gateway:
            for index,(model,selector,route) in enumerate(scheduled):
                if index: time.sleep(args.gap)
                fields = thinking.parameters(model,selector)
                print(f'[{index+1}/{len(scheduled)}] {model["alias"]} :: {selector} :: {route}',flush=True)
                print('  WebOS controls: '+json.dumps(fields,sort_keys=True),flush=True)
                if route == 'direct':
                    payload = {'model':model['id'],'messages':[{'role':'user','content':PROMPT}], 'stream':True, **fields}
                    if model.get('output_tokens') is not None:
                        payload['max_tokens'] = model['output_tokens']
                    url, credential = qcodex.BASE+'/chat/completions',key
                else:
                    port,credential = gateway
                    payload = {'model':model['id'],'input':PROMPT,'stream':True,'reasoning':{'effort':selector}}
                    url = f'http://127.0.0.1:{port}/v1/responses'
                result = collect_stream(url, credential, payload, args.timeout, model['alias'])
                result.update(model=model['id'], route=route, selector=selector, expected_webos_thinking_fields=fields,
                    output_tokens=model.get('output_tokens'), timestamp_utc=datetime.now(timezone.utc).isoformat(),
                    evidence=model['thinking']['evidence'], schema=1)
                # Error strings could echo headers on an upstream failure; redact exact known secrets.
                raw = json.dumps(result).replace(key,'[REDACTED]').replace(credential,'[REDACTED]')
                import os, stat
                fd = os.open(output, os.O_WRONLY | os.O_APPEND | os.O_CREAT | getattr(os,'O_NOFOLLOW',0), 0o600)
                with os.fdopen(fd,'a',encoding='utf8') as stream:
                    info = os.fstat(stream.fileno())
                    if not stat.S_ISREG(info.st_mode) or info.st_uid != os.getuid():
                        raise RuntimeError('Results file must be a regular file owned by this user')
                    os.fchmod(stream.fileno(),0o600)
                    stream.write(raw+'\n'); stream.flush()
                    os.fsync(stream.fileno())
                print(f'  {result["status"]} | HTTP {result["http_status"]} | {result["elapsed_s"]:.2f}s | '
                      f'reasoning chars={result["reasoning_chars"]} | finish={result["finish_reason"]}',flush=True)
                if result['http_status'] in (202,401,403,429) or result['status'] in ('timeout','interrupted'):
                    print('Stopped scheduling. No retry/fallback. Honor Retry-After if supplied: '+str(result.get('retry_after')))
                    return 130 if result['status']=='interrupted' else 2
    print('Finished. Acceptance and exposed reasoning were measured; one trial cannot prove an effort-quality effect.')
    return 0
