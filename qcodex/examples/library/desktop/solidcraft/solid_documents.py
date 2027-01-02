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


def inspection_receipt(reply, document):
    """Label the actual request target without rewriting measured values or changing tabs."""
    if failed(reply):
        return reply
    result = reply["result"]
    parts = result.get("content")
    if not isinstance(parts, list) or len(parts) != 1:
        return reply
    part = parts[0]
    if not isinstance(part, dict) or part.get("type") != "text":
        return reply
    text = part.get("text")
    if not isinstance(text, str) or not text.lstrip().startswith("{"):
        return reply
    try:
        data = json.loads(text)
    except ValueError:
        return reply
    if "document_id" in data:
        return reply
    if "structuredContent" in result:
        structured = result["structuredContent"]
        if not isinstance(structured, dict) or structured.get("result") != data:
            return reply
        structured["result"] = {"document_id": document, **data}
    # The original text can contain more decimal places than a Python float.
    header = json.dumps({"document_id": document}, separators=(",", ":"))
    part["text"] = text.replace("{", header[:-1] + ("," if data else ""), 1)
    return reply


class Designs:
    def __init__(self, first, send, argv, base, linked=False):
        self.first = self.active = first
        self.workers = [first]
        self.recent = [first]
        self.started = set()
        self.send, self.argv, self.base, self.linked = send, argv, base, linked
        self.init = None
        # None follows the editor until the client chooses a design. An
        # unresolved choice must never fall back to someone else's tab.
        self.linked_id = None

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
                isinstance(d, dict)
                and isinstance(d.get("document_id"), str)
                and bool(d["document_id"].strip())
                and isinstance(d.get("name"), str)
                and type(d.get("dirty")) is bool
                for d in rows
            )
            or len({d["document_id"] for d in rows}) != len(rows)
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
        if not matches and self.linked and target == self.linked_id:
            raise ValueError(
                "The linked design is closed. Use document.list and document.activate to select a design."
            )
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

    def inspect_tab(self, key, cmd, *, worker=None, **params):
        args = {"command": cmd, "params": params}
        if key is not None:
            args["document"] = key
        req = {
            "jsonrpc": "2.0",
            "id": "read-" + uuid4().hex,
            "method": "tools/call",
            "params": {
                "name": "execute",
                "arguments": args,
            },
        }
        return payload(self.send(req, worker))

    def disk_check(self, path, key, worker):
        """Open a saved SC file read-only with the same CLI and path policy.

        The second process is temporary and never joins the tab directory.
        Keep edits, undo history, display selection and the original ID intact.
        """
        here = self.inspect_tab(key, "doc.info", worker=worker)
        if here["document_id"] != key or not equivalent(here.get("path"), path):
            raise ValueError("The open design changed.")
        if here["unsaved"]:
            return {
                "status": "unsaved",
                "note": "Kept the open edits. The saved file cannot confirm those changes.",
            }
        probe = self.start()
        try:
            loaded = self.inspect_tab(
                None, "doc.open", worker=probe, path=path, read_only=True
            )
            disk = self.inspect_tab(None, "doc.info", worker=probe)
            if not disk["read_only"] or not equivalent(disk.get("path"), path):
                raise ValueError("The read-only reopen could not be verified.")
            if self.inspect_tab(key, "doc.info", worker=worker) != here:
                raise ValueError("The design changed during verification.")
            stamp = disk.get("disk")
            if not stamp or not stamp.get("modified_ns") or stamp != here.get("disk"):
                return {
                    "status": "unconfirmed",
                    "note": "The disk file and the tab have different or unavailable file stamps. The open tab was preserved.",
                }
            errors = loaded["errors"]
            return {
                "status": "opened" if not errors else "errors",
                "read_only": True,
                "features": loaded["features"],
                "errors": errors,
                "purpose": "verify_saved_copy",
                "temporary": True,
                "note": "QCodex checked the saved copy with a temporary read-only reader and closed it. Further calls use the original tab with its existing permissions.",
            }
        finally:
            self.retire(probe)

    def verify_reuse(self, reply, worker, path):
        if (
            failed(reply)
            or "--headless" not in self.argv
            or not isinstance(path, str)
            or not path.lower().endswith((".sc", ".solidcraft"))
        ):
            return reply
        try:
            info = payload(reply)
            if info.get("already_open") is not True or not info.get("document_id"):
                return reply
            extra = self.disk_check(path, info["document_id"], worker)
        except (
            ValueError,
            TypeError,
            KeyError,
            AttributeError,
            StopIteration,
            EOFError,
            OSError,
            subprocess.SubprocessError,
        ):
            extra = {
                "status": "unconfirmed",
                "note": "The tab is open. A separate read-only check of the disk file was unavailable.",
            }
        return update_receipt(reply, disk_check=extra)

    def resume(self, req, worker, doc):
        key = doc["document_id"]
        design = self.inspect_tab(key, "document.inspect", worker=worker)
        info = self.inspect_tab(key, "doc.info", worker=worker)
        if info["document_id"] != key or not equivalent(info["path"], doc["path"]):
            raise ValueError("The open design changed. Run document.list.")
        reply = response(
            req,
            {
                "document_id": key,
                "path": doc["path"],
                "name": doc["name"],
                "features": len(design["timeline"]),
                "errors": sum(bool(t.get("error")) for t in design["timeline"]),
                "already_open": True,
                "reloaded": False,
                "dirty": info["unsaved"],
                "read_only": info["read_only"],
            },
        )
        self.activate(worker)
        return self.verify_reuse(reply, worker, doc["path"])

    def previous_open(self, result, path, before):
        """Resolve a pre-ID desktop receipt without sampling the shown tab."""
        if not equivalent(result.get("path"), path):
            raise ValueError("Unexpected open receipt.")
        rows = self.probe(None)["documents"]
        ids = {row["document_id"] for row in before}
        matches = [row for row in rows if equivalent(row.get("path"), path)]
        if matches:
            (only,) = matches
            if result.get("already_open") and not any(
                row["document_id"] == only["document_id"]
                and equivalent(row.get("path"), path)
                for row in before
            ):
                raise ValueError("The original tab changed while reopening.")
            return only["document_id"]
        # STEP files become unsaved designs with no backing path. Accept a
        # single new tab only after checking the imported feature itself.
        if not path.lower().endswith((".step", ".stp")) or not result.get(
            "content_sha256"
        ):
            raise ValueError("No matching document.")
        (row,) = [row for row in rows if row["document_id"] not in ids]
        key = row["document_id"]
        if row.get("path") or not row["dirty"]:
            raise ValueError("The imported design could not be identified.")
        design = self.inspect_tab(key, "document.inspect")
        features = design["timeline"]
        if (
            design.get("path")
            or design.get("name") != row["name"]
            or not features
            or len(features) != result.get("features")
        ):
            raise ValueError("The imported design changed.")
        data = self.inspect_tab(key, "timeline.inspect", feature=features[0]["id"])
        source = data["definition"]["file"]
        if data.get("type") != "import" or not (
            equivalent(source, path)
            if os.path.isabs(source)
            else source == os.path.basename(path)
        ):
            raise ValueError("Unexpected import source.")
        return key

    def remember(self, reply, worker, path=None, before=None):
        """Use the reply's document, never a later sample of the front tab."""
        if failed(reply):
            return reply
        try:
            result = payload(reply)
            key = result.get("document_id")
            if not key and not self.linked:
                key = self.one(worker)["document_id"]
            if not key and path and self.linked and before is not None:
                key = self.previous_open(result, path, before)
            if not isinstance(key, str) or not key.strip():
                raise ValueError("Unknown design.")
        except (
            ValueError,
            TypeError,
            KeyError,
            IndexError,
            OSError,
            EOFError,
            StopIteration,
            AttributeError,
        ):
            if self.linked:
                self.linked_id = ""
            return update_receipt(
                reply,
                link_warning="The command completed. Use document.list and document.activate to select its exact document_id before editing.",
            )
        if self.linked:
            self.linked_id = key
        return update_receipt(reply, document_id=key)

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
        opening = tool == "open" or cmd == "doc.open"
        if "document" in args and (
            not isinstance(args["document"], str)
            or not args["document"].strip()
            or args["document"].strip().isdecimal()
        ):
            raise ValueError(
                "Use the exact document_id from document.list. A tab number can change."
            )
        if creating and "name" in par:
            check_title(par["name"])
        if (
            "new_tab" in par
            and (creating or tool == "open" or cmd == "doc.open")
            and type(par["new_tab"]) is not bool
        ):
            raise ValueError("new_tab must be true or false.")
        if self.linked and tool == "batch" and args.get("dry_run") is not True:
            for step in args.get("commands") or []:
                if isinstance(step, dict) and step.get("command", step.get("id")) in (
                    "file.new",
                    "doc.open",
                    "doc.recover",
                    "file.import",
                    "document.close",
                    "document.activate",
                    "view.next_tab",
                    "view.previous_tab",
                    "component.edit_in_place",
                    "component.finish_edit",
                ):
                    raise ValueError(
                        "Run the tab change separately, then batch edits on that design."
                    )
        if self.linked and self.linked_id is not None and "document" not in args:
            # A session may share this editor with a person and other clients.
            # These commands explicitly choose a design or query the window.
            global_call = (
                opening
                or (creating and par.get("new_tab", True))
                or cmd in ("document.list", "document.activate")
                or tool in ("list_commands", "describe_command", "skill_reference")
            )
            if not global_call:
                if not self.linked_id:
                    raise ValueError(
                        "Choose the design with document.list and document.activate before continuing."
                    )
                args = dict(args, document=self.linked_id)
                req = command(req, tool, args)
        worker = (
            None
            if self.linked
            else self.active
            if "document" not in args
            else self.find(args["document"])
        )
        if tool == "inspect_design":
            # The window can change focus at any time. Use only an explicit target
            # or our existing link. Each background worker owns a single design.
            key = args.get("document")
            if key is None and not self.linked:
                key = self.one(worker)["document_id"]
                req = command(req, tool, dict(args, document=key))
            reply = self.send(req, worker)
            return inspection_receipt(reply, key) if key else reply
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
            before = self.probe(None)["documents"] if opening else None
            reply = self.send(req)
            if (
                opening
                or creating
                or cmd
                in (
                    "document.activate",
                    "file.import",
                    "view.next_tab",
                    "view.previous_tab",
                    "component.edit_in_place",
                    "component.finish_edit",
                )
            ):
                reply = self.remember(
                    reply, None, par.get("path") if opening else None, before
                )
                if opening:
                    return self.verify_reuse(reply, None, par.get("path"))
                return reply
            if cmd == "document.close" and par.get("then_activate"):
                return self.remember(reply, None)
            if cmd in ("file.revert_saved", "doc.recover") and (
                "document" not in args or args["document"] == self.linked_id
            ):
                return self.remember(reply, None)
            return reply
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
                    # A normal reopen shows the design already here, just as a
                    # linked editor does. Let the native reader validate aliases,
                    # explicit read options and batch operations.
                    if (
                        tool != "batch"
                        and (
                            set(fields) == {"path"}
                            or (
                                tool == "open"
                                and set(fields) == {"path", "screenshot"}
                                and fields["screenshot"] is False
                            )
                        )
                        and fields["path"].lower().endswith((".sc", ".solidcraft"))
                        and doc["path"] == fields["path"]
                    ):
                        return self.resume(req, other, doc)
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
        if opening and tool != "batch":
            reply = self.remember(reply, next_worker)
        if keep and not failed(reply):
            return update_receipt(
                reply,
                kept_open={
                    k: current[k] for k in ("name", "document_id", "path", "dirty")
                },
            )
        return reply
