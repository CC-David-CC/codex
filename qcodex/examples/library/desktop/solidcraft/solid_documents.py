"""Keep independent SolidCraft drafts for the lifetime of a QCodex MCP session.

The desktop already owns its tabs. In background mode each open design keeps
its own native worker, document ID, undo history, checkpoints and permissions.
No design is serialized, renamed or written to disk when another is created.
"""

import json
import os
import re
import subprocess
import unicodedata
from uuid import uuid4


def response(req, data, failed=False):
    result = {
        "content": [
            {
                "type": "text",
                "text": data
                if failed
                else json.dumps(data, ensure_ascii=False, indent=2),
            }
        ]
    }
    if failed:
        result["isError"] = True
    return {"jsonrpc": "2.0", "id": req.get("id"), "result": result}


def failed(reply):
    return (
        not reply or "error" in reply or reply.get("result", {}).get("isError", False)
    )


def payload(reply):
    if failed(reply):
        raise ValueError("Could not verify this document. No further action was sent.")
    result = reply["result"]
    value = result.get("structuredContent", {}).get("result")
    if value is None:
        value = json.loads(
            next(x["text"] for x in result["content"] if x["type"] == "text")
        )
    if not isinstance(value, dict):
        raise TypeError("No document receipt.")
    return value


def command(req, tool, args):
    return {**req, "params": {**req["params"], "name": tool, "arguments": args}}


def equivalent(a, b):
    if not isinstance(a, str) or not isinstance(b, str) or not a or not b:
        return False
    try:
        return os.path.samefile(a, b)
    except OSError:
        return os.path.abspath(a) == os.path.abspath(b)


def untitled(names):
    label = "Untitled"
    index = 1
    while label in names:
        index += 1
        label = f"Untitled {index}"
    return label


def default_path(base, title, open_paths=()):
    # A title is never interpreted as a supplied file path.
    stem = "".join(
        " " if c in '<>:"/\\|?*' or unicodedata.category(c).startswith("C") else c
        for c in title
    )
    stem = re.sub(r"\s+", " ", stem).strip(" .")
    if stem.casefold().endswith(".sc"):
        stem = stem[:-3].rstrip(" .")
    stem = stem.encode()[:220].decode(errors="ignore").rstrip(" .") or "Untitled"
    if re.match(r"^(CON|PRN|AUX|NUL|COM[1-9]|LPT[1-9])(\.|$)", stem, re.IGNORECASE):
        stem = "_" + stem
    index = 1
    while True:
        dest = base / (stem + ("" if index == 1 else " " + str(index)) + ".sc")
        if not os.path.lexists(dest) and not any(
            equivalent(str(dest), p) for p in open_paths
        ):
            return str(dest)
        index += 1


def check_title(title):
    if (
        not isinstance(title, str)
        or not title
        or title.strip() != title
        or len(title.encode("utf-8")) > 240
        or title in (".", "..")
        or any(
            unicodedata.category(c) in ("Cc", "Cs")
            or c in "/\\:\u061c\u200e\u200f\ufeff"
            or 0x2028 <= ord(c) <= 0x202E
            or 0x2066 <= ord(c) <= 0x2069
            for c in title
        )
    ):
        raise ValueError(
            "Use a plain design title of up to 240 UTF-8 bytes. Choose the file path when saving."
        )


def update_receipt(reply, **fields):
    try:
        data = payload(reply)
        data.update(fields)
        result = reply["result"]
        for part in result.get("content", []):
            if part.get("type") == "text":
                part["text"] = json.dumps(data, ensure_ascii=False, indent=2)
                break
        if "structuredContent" in result:
            result["structuredContent"]["result"] = data
    except (TypeError, ValueError, AttributeError, KeyError, StopIteration):
        # Never report a confirmed native operation as failed merely because an
        # optional text receipt could not be annotated. The directory remains live.
        pass
    return reply


class Designs:
    def __init__(self, first, send, argv, base, linked=False):
        self.first = self.active = first
        self.workers = [first]
        self.recent = [first]
        self.started = set()
        self.send, self.argv, self.base, self.linked = send, argv, base, linked
        self.init = None

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        for worker in list(self.workers):
            if worker is not self.first:
                self.retire(worker)

    def retire(self, worker):
        if worker in self.workers:
            self.workers.remove(worker)
            self.recent.remove(worker)
            self.started.discard(worker)
        try:
            worker.stdin.close()
            worker.wait(timeout=8)
        except (OSError, subprocess.TimeoutExpired):
            if worker.poll() is None:
                worker.terminate()
                try:
                    worker.wait(timeout=4)
                except subprocess.TimeoutExpired:
                    worker.kill()
                    worker.wait()
        finally:
            worker.stdout.close()

    def start(self):
        if self.init is None:
            raise ValueError("Initialize SolidCraft before starting a design.")
        worker = subprocess.Popen(
            self.argv,
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            text=True,
            encoding="utf-8",
        )
        try:
            if failed(self.send(self.init, worker)):
                raise ValueError("SolidCraft did not initialize a second design.")
            self.send({"jsonrpc": "2.0", "method": "notifications/initialized"}, worker)
            return worker
        except BaseException:
            self.retire(worker)
            raise

    def probe(self, worker):
        req = {
            "jsonrpc": "2.0",
            "id": "list-" + uuid4().hex,
            "method": "tools/call",
            "params": {
                "name": "execute",
                "arguments": {"command": "document.list", "params": {}},
            },
        }
        data = payload(self.send(req, worker))
        rows = data.get("documents", [])
        if (
            not isinstance(rows, list)
            or not rows
            or not all(
                isinstance(d.get("document_id"), str)
                and isinstance(d.get("name"), str)
                and type(d.get("dirty")) is bool
                for d in rows
            )
        ):
            raise ValueError("SolidCraft did not identify its active document.")
        return data

    def one(self, worker):
        state = self.probe(worker)
        rows = state["documents"]
        if len(rows) != 1 or rows[0]["document_id"] != state.get("active_document_id"):
            raise ValueError(
                "Background design identity changed. List the designs again."
            )
        return {**rows[0], "active": worker is self.active}

    def directory(self):
        return [(w, self.one(w)) for w in self.workers]

    def listing(self):
        rows = [r for _, r in self.directory()]
        return {
            "documents": rows,
            "active_document_id": next(r["document_id"] for r in rows if r["active"]),
            "start_page": False,
        }

    def find(self, request):
        if not isinstance(request, str) or not request.strip():
            raise ValueError("Use a document_id from document.list.")
        rows = self.directory()
        matches = [w for w, d in rows if d["document_id"] == request]
        if not matches:
            matches = [
                w
                for w, d in rows
                if d["name"] == request or equivalent(d.get("path"), request)
            ]
        if len(matches) != 1:
            raise ValueError(
                "Multiple or missing designs. Run execute document.list and use the exact document_id."
            )
        return matches[0]

    def save_state(self, worker, args):
        state = self.probe(worker)
        target = args.get("document", state.get("active_document_id"))
        matches = [d for d in state["documents"] if d["document_id"] == target]
        if not matches:
            matches = [
                d
                for d in state["documents"]
                if d["name"] == target or equivalent(d.get("path"), target)
            ]
        if len(matches) != 1:
            raise ValueError("Specify the exact document_id before saving.")
        design = matches[0]
        rows = list(state["documents"])
        if not self.linked:
            rows.extend(
                self.one(other) for other in self.workers if other is not worker
            )
        return design, rows

    @staticmethod
    def check_destination(rows, path, owner):
        # Overwrite permits replacing a file. It does not make another open
        # document the source of this save. Resolve identities before writing.
        for row in rows:
            if row["document_id"] != owner and equivalent(row.get("path"), path):
                raise ValueError(
                    f"The destination is already open in document {row['document_id']}. "
                    "No file was written. Run document.list and check the intended design. "
                    "Save that document by ID or choose a different path."
                )

    def save(self, req, worker, args, cmd, params):
        design, rows = self.save_state(worker, args)
        options = dict(args, document=design["document_id"])
        if "path" in params or design.get("path"):
            path = params.get("path", design.get("path"))
            self.check_destination(rows, path, design["document_id"])
        else:
            path = default_path(
                self.base, design["name"], [r.get("path") for r in rows]
            )
            if cmd:
                options["params"] = dict(params, path=path, overwrite=False)
            else:
                options.update(path=path, overwrite=False)
        return self.send(command(req, "execute" if cmd else "save", options), worker)

    def check_batch_destinations(self, worker, args):
        steps = args.get("commands")
        if not isinstance(steps, list):
            return
        owner = None
        rows = None
        changed = False
        for step in steps:
            if not isinstance(step, dict):
                continue
            name = step.get("command", step.get("id"))
            fields = step.get("params", step.get("args", {}))
            if name in (
                "file.new",
                "doc.open",
                "doc.recover",
                "document.activate",
                "document.close",
            ):
                changed = True
            if name not in ("file.save", "file.save_as", "file.copy") or not isinstance(
                fields, dict
            ):
                continue
            path = fields.get("destination" if name == "file.copy" else "path")
            if not path:
                continue
            if rows is None:
                design, rows = self.save_state(worker, args)
                owner = design["document_id"]
            # A different target earlier in a batch may change the active ID.
            # A save to an open file after that change must be sent separately.
            self.check_destination(
                rows, path, None if changed or name == "file.copy" else owner
            )

    def __call__(self, req, target=None):
        if target is not None:
            return self.send(req, target)
        if req.get("method") == "initialize":
            self.init = req
        if req.get("method") != "tools/call":
            return self.send(req, None if self.linked else self.active)
        try:
            return self.route(req)
        except (
            ValueError,
            KeyError,
            AttributeError,
            IndexError,
            TypeError,
            StopIteration,
            OSError,
            EOFError,
        ) as exc:
            return response(
                req,
                str(exc)
                or "Could not verify design. Check the editor before continuing.",
                True,
            )

    def route(self, req):
        packet = req["params"]
        tool = packet["name"]
        args = packet.get("arguments", {})
        if not isinstance(args, dict):
            raise TypeError("Provide an object with tool arguments.")
        cmd = args.get("command") if tool == "execute" else None
        par = args.get("params", {}) if cmd else args
        if cmd and not isinstance(par, dict):
            raise ValueError("Provide an object with command parameters.")
        creating = tool == "new_design" or cmd == "file.new"
        if creating and "name" in par:
            check_title(par["name"])
        if (
            "new_tab" in par
            and (creating or tool == "open" or cmd == "doc.open")
            and type(par["new_tab"]) is not bool
        ):
            raise ValueError("new_tab must be true or false.")
        worker = (
            None
            if self.linked
            else self.active
            if "document" not in args
            else self.find(args["document"])
        )
        if (
            tool == "save"
            or cmd == "file.save"
            or (cmd == "file.save_as" and "path" in par)
        ):
            return self.save(req, worker, args, cmd, par)
        if cmd == "file.copy" and par.get("destination"):
            _, rows = self.save_state(worker, args)
            self.check_destination(rows, par["destination"], None)
        if tool == "batch":
            self.check_batch_destinations(worker, args)
        if self.linked:
            # Native tabs already preserve dirty work. Keep previously saved
            # designs open too, and pin subsequent commands to our own new tab.
            if (
                creating or tool == "open" or cmd == "doc.open"
            ) and "new_tab" not in par:
                opts = dict(par, new_tab=True)
                if creating and "name" not in opts:
                    rows = self.probe(None)["documents"]
                    opts["name"] = untitled({d["name"] for d in rows})
                req = command(req, tool, dict(args, params=opts) if cmd else opts)
            return self.send(req)
        if cmd == "document.list" and not par:
            return response(req, self.listing())
        if cmd == "document.activate":
            if set(par) != {"document_id"}:
                raise ValueError("Use document.activate with the exact document_id.")
            chosen = self.find(par["document_id"])
            reply = self.send(req, chosen)
            if not failed(reply):
                self.activate(chosen)
            return reply
        if cmd == "document.close" and len(self.workers) > 1:
            return self.close_design(req, worker, par)
        if creating or tool == "open" or cmd in ("doc.open", "doc.recover"):
            return self.change(req, worker, tool, args, cmd, par)
        if tool == "batch":
            steps = args.get("commands")
            if isinstance(steps, list):
                changes = [
                    (i, step, step.get("command", step.get("id")))
                    for i, step in enumerate(steps)
                    if isinstance(step, dict)
                    and step.get("command", step.get("id"))
                    in (
                        "file.new",
                        "doc.open",
                        "doc.recover",
                        "document.close",
                        "document.activate",
                    )
                ]
                if changes:
                    i, step, first = changes[0]
                    if (
                        len(changes) > 1
                        or i != 0
                        or first not in ("file.new", "doc.open", "doc.recover")
                    ):
                        raise ValueError(
                            "Begin a batch with New or Open and edit one design at a time. Run tab switches separately."
                        )
                    params = step.get("params", {})
                    if not isinstance(params, dict):
                        raise ValueError("Provide command parameters as an object.")
                    if first == "file.new" and "name" in params:
                        check_title(params["name"])
                    if args.get("dry_run") is not True:
                        return self.change(req, worker, tool, args, first, params)
        return self.send(req, worker)

    def activate(self, worker):
        self.active = worker
        if worker in self.recent:
            self.recent.remove(worker)
        self.recent.append(worker)

    def close_design(self, req, worker, par):
        # Validate the destination before closing anything. Native close
        # validates the active id and enforces its dirty/discard contract.
        options = dict(par)
        following = None
        if "then_activate" in options:
            follow = options.pop("then_activate")
            following = self.find(follow)
            if following is worker or self.one(following)["document_id"] != follow:
                raise ValueError("then_activate must identify another open design.")
        active = following or next(
            item for item in reversed(self.recent) if item is not worker
        )
        next_id = self.one(active)["document_id"]
        packet = command(
            req, "execute", dict(req["params"]["arguments"], params=options)
        )
        reply = self.send(packet, worker)
        if failed(reply):
            return reply
        self.retire(worker)
        self.activate(active)
        return update_receipt(
            reply,
            document_id=next_id,
            active_document_id=next_id,
            documents=len(self.workers),
        )

    def change(self, req, worker, tool, args, cmd, params):
        opening = tool == "open" or cmd == "doc.open"
        rows = self.directory()
        current = next(d for w, d in rows if w is worker)
        fields = dict(params)
        force = fields.pop("new_tab", False)
        if type(force) is not bool:
            raise ValueError("new_tab must be true or false.")
        if opening and isinstance(fields.get("path"), str):
            for other, doc in rows:
                if equivalent(doc.get("path"), fields["path"]):
                    if doc["dirty"]:
                        raise ValueError(
                            "This file has open edits. Use document.activate with its document_id, then inspect the design."
                        )
                    worker, current, force = other, doc, False
                    break
        keep = (
            force
            or current["dirty"]
            or bool(
                current.get("path")
                and not (opening and equivalent(current["path"], fields.get("path")))
            )
            or (
                not current.get("path")
                and (current["name"] != "Untitled" or worker in self.started)
            )
        )
        if not opening and cmd != "doc.recover" and "name" not in fields:
            names = {d["name"] for w, d in rows if keep or w is not worker}
            fields["name"] = untitled(names)
        if tool == "batch":
            first, *rest = args["commands"]
            options = dict(args, commands=[dict(first, params=fields), *rest])
        else:
            options = dict(args, params=fields) if cmd else fields
        if keep:
            options.pop("document", None)
        packet = command(req, tool, options)
        next_worker = self.start() if keep else worker
        try:
            reply = self.send(packet, next_worker)
            # A non-transactional batch can leave usable partial work.
            # Preserve that session, including its undo stack.
            if failed(reply) and not (
                keep and tool == "batch" and self.one(next_worker)["dirty"]
            ):
                return reply
            if keep:
                self.workers.append(next_worker)
            self.started.add(next_worker)
            self.activate(next_worker)
        finally:
            if keep and next_worker not in self.workers:
                self.retire(next_worker)
        if keep and not failed(reply):
            return update_receipt(
                reply,
                kept_open={
                    k: current[k] for k in ("name", "document_id", "path", "dirty")
                },
            )
        return reply
