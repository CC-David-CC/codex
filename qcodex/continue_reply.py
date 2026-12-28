"""One opt-in, tool-free extension of a visible assistant reply."""

import argparse
import http.client
import json
from pathlib import Path
import secrets
import sys
from uuid import uuid4


MAX_INPUT = 8_000_000


def read_text(path):
    # Binary I/O keeps CRLF, tabs, leading indentation and trailing spaces.
    if path is None:
        raw = sys.stdin.buffer.read(MAX_INPUT + 1)
    else:
        with path.open("rb") as stream:
            raw = stream.read(MAX_INPUT + 1)
    if len(raw) > MAX_INPUT:
        raise ValueError("Input exceeds the 8 MB limit.")
    return raw.decode("utf-8")


def checked_messages(rows):
    if not isinstance(rows, list) or not rows:
        raise ValueError("Expected a nonempty JSON array of text messages.")
    start = 0
    for i, row in enumerate(rows):
        if not isinstance(row, dict) or set(row) != {"role", "content"}:
            raise ValueError("Each message must contain only role and content.")
        if i == 0 and row["role"] == "system":
            start = 1
        elif row["role"] != ("user" if (i - start) % 2 == 0 else "assistant"):
            raise ValueError("Use optional system text followed by alternating user and assistant text.")
        text = row["content"]
        if (not isinstance(text, str) or not text or "\0" in text
                or (row["role"] != "assistant" and not text.strip())):
            raise ValueError("Each message must contain nonempty text without NUL bytes.")
        text.encode("utf-8")
    if rows[-1]["role"] != "assistant":
        raise ValueError("Supply the incomplete assistant reply as the last message.")
    return rows


def options(argv):
    parser = argparse.ArgumentParser(
        prog="qcodex continue-reply",
        description="Continue an assistant's text without tools. Prints the joined reply once.",
        allow_abbrev=False,
    )
    parser.add_argument("-m", "--model", required=True, help="WebOS model ID or alias")
    parser.add_argument("--prompt", help="user question for --stdin or --prefix-file")
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--stdin", action="store_true", help="read the assistant prefix from stdin")
    source.add_argument("--prefix-file", type=Path, help="read a UTF-8 assistant prefix verbatim")
    source.add_argument("--messages", type=Path, help="JSON array ending with the assistant prefix")
    parser.add_argument("--output-tokens", type=int, default=256, help="maximum new tokens (default 256)")
    parser.add_argument("--max-cc", type=int, help="optional WebOS credit ceiling for this request")
    parser.add_argument("--receipt", action="store_true",
                        help="check settled CC and tokens on stderr or in --json (no effect with --dry-run)")
    output = parser.add_mutually_exclusive_group()
    output.add_argument("--suffix-only", action="store_true", help="print just the generated text")
    output.add_argument("--json", action="store_true", help="separate prefix, suffix, finish reason and usage")
    output.add_argument("--dry-run", action="store_true", help="print the request locally, without account access")
    args = parser.parse_args(argv)
    if not 1 <= args.output_tokens <= 400000:
        parser.error("Use 1 to 400000 output tokens.")
    if args.max_cc is not None and not 1 <= args.max_cc <= 2400000:
        parser.error("Use a credit ceiling from 1 to 2400000.")
    if args.messages is not None:
        if args.prompt is not None:
            parser.error("--messages already supplies the question. Omit --prompt.")
        try:
            rows = json.loads(read_text(args.messages))
        except (json.JSONDecodeError, RecursionError):
            parser.error("Expected a JSON array of messages.")
    else:
        if not args.prompt or not args.prompt.strip():
            parser.error("Supply --prompt with --stdin or --prefix-file.")
        rows = [{"role": "user", "content": args.prompt},
                {"role": "assistant", "content": read_text(args.prefix_file)}]
    data = {"messages": checked_messages(rows), "continue_final_message": True,
            "add_generation_prompt": False, "max_tokens": args.output_tokens, "stream": False}
    if args.max_cc is not None:
        data["webos_max_cc"] = args.max_cc
    return args, data


def result_parts(response):
    choices = response.get("choices") if isinstance(response, dict) else None
    if not isinstance(choices, list) or len(choices) != 1 or not isinstance(choices[0], dict):
        raise RuntimeError("Expected exactly one reply continuation.")
    choice = choices[0]
    message = choice.get("message")
    if (not isinstance(message, dict) or message.get("role") != "assistant"
            or not isinstance(message.get("content"), str) or message.get("tool_calls")
            or message.get("function_call") or message.get("refusal")
            or choice.get("finish_reason") not in ("stop", "length")):
        raise RuntimeError("The server did not return a plain assistant continuation.")
    return message["content"], choice["finish_reason"]


def read_receipt(q, thread, turn, model):
    """This turn is unique to one POST. Never let a missing receipt lose the reply."""
    try:
        row = q.turn_usage(thread, turn, True)
        fields = ("cc", "resident", "host_ram", "local_disk", "evaluated", "accepted", "elapsed_ms")
        if (row["workers"] != [model] or type(row["requests"]) is not int or row["requests"] != 1
                or type(row["pending"]) is not int or row["pending"] not in (0, 1)):
            return None
        if row["pending"]:
            return {"pending": 1, "requests": 1, "workers": [model]}
        if (type(row["completed"]) is not int or row["completed"] != 1
                or any(type(row[k]) is not int or row[k] < 0 for k in fields)):
            return None
        details = q.usage_assessment(row)
        return {k: row[k] for k in ("pending", "requests", "workers", "completed", *fields)} | details
    except (RuntimeError, OSError, KeyError, ValueError, TypeError, AttributeError, http.client.HTTPException):
        return None


def main(q, argv):
    args, data = options(argv)
    if args.dry_run:
        data["model"] = q.resolve_model(args.model, q.load_registry())
        print(json.dumps(data, ensure_ascii=False, indent=2))
        return 0

    key = q.get_key()
    listing = q.discovery(key)
    model = q.resolve_model(args.model, q.load_registry(listing))
    selected = [entry["webos"] for entry in listing if entry.get("id") == model]
    if (len(selected) != 1 or selected[0].get("maintenance") is not False
            or selected[0].get("continue_final_message") is not True):
        raise RuntimeError(f"{model} does not advertise assistant continuation. No generation requested.")
    if args.output_tokens > selected[0]["max_output_tokens"]:
        raise RuntimeError("This model has a smaller output limit. Reduce --output-tokens.")
    data["model"] = model
    order = "continue-reply-" + secrets.token_hex(16)
    headers = {"Idempotency-Key": order}
    lookup = ""
    if args.receipt:
        if selected[0].get("turn_usage") is not True:
            raise RuntimeError("This worker does not advertise turn receipts. No generation requested.")
        thread, turn = uuid4(), uuid4()
        headers.update({"X-WebOS-QCodex-Thread": str(thread), "X-WebOS-QCodex-Turn": str(turn)})
        lookup = f" Check with qcodex turn-usage --thread {thread} --turn {turn} --summary"
    try:
        status, response = q.http_json(q.BASE + "/chat/completions", key, data, timeout=800000,
                                       extra_headers=headers)
    except (OSError, ValueError, http.client.HTTPException):
        raise RuntimeError(f"Continuation outcome unknown. No retry sent. Check usage for {order}.{lookup}") from None
    if status != 200:
        raise RuntimeError(f"Continuation returned HTTP {status}. No retry sent. Request {order}.{lookup}")
    try:
        suffix, reason = result_parts(response)
    except RuntimeError as exc:
        raise RuntimeError(f"{exc} No retry sent. Request {order}.{lookup}") from None
    prefix = data["messages"][-1]["content"]
    if not args.json:
        sys.stdout.buffer.write((suffix if args.suffix_only else prefix + suffix).encode("utf-8"))
        sys.stdout.buffer.flush()
    extra = {}
    if args.receipt:
        receipt = read_receipt(q, thread, turn, model)
        extra.update(thread=str(thread), turn=str(turn), receipt=receipt)
        if not receipt or receipt["pending"]:
            state = "pending" if receipt else "unavailable"
            print(f"Turn receipt {state}.{lookup}", file=sys.stderr)
        elif not args.json:
            print(q.turn_summary(receipt), file=sys.stderr)
    if args.json:
        print(json.dumps({"model": model, "prefix": prefix, "suffix": suffix, "finish_reason": reason,
                          "usage": response.get("usage"), **extra}, ensure_ascii=False))
    if reason == "length":
        print("Output limit reached. The reply is still partial.", file=sys.stderr)
        return 3
    return 0
