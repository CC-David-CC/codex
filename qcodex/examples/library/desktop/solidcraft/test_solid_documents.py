"""Check target identity across a focus switch, reopens and older STEP imports."""

import json
import tempfile
import unittest
from pathlib import Path

from solid_documents import Designs, failed, payload, response


class SharedEditor(unittest.TestCase):
    def setUp(self):
        root = tempfile.TemporaryDirectory()
        self.addCleanup(root.cleanup)
        self.folder = Path(root.name).resolve()
        self.file = self.folder / "Review.sc"
        self.file.write_bytes(b"not modified")
        self.a = {
            "document_id": "doc-a",
            "name": "Review",
            "path": str(self.file),
            "dirty": False,
        }
        self.b = {"document_id": "doc-b", "name": "Other", "path": None, "dirty": True}
        self.visible = "doc-b"
        self.rows = [self.b]
        self.opened = [self.b, self.a]
        self.open_reply = {"path": str(self.file)}
        self.import_source = "Block.step"
        self.sent = []
        self.link = Designs(None, self.send, [], self.folder, linked=True)

    def send(self, req, worker=None):
        self.assertIsNone(worker)
        tool = req["params"]["name"]
        args = req["params"]["arguments"]
        cmd = args.get("command", tool)
        self.sent.append((cmd, args))
        if cmd == "document.list":
            if self.rows is None:
                return response(req, "editor unavailable", True)
            return response(
                req, {"active_document_id": self.visible, "documents": self.rows}
            )
        if cmd in ("open", "doc.open"):
            self.rows = self.opened
            if self.open_reply is None:
                return response(req, "open failed", True)
            reply = response(req, self.open_reply)
            reply["result"]["structuredContent"] = {"result": dict(self.open_reply)}
            return reply
        if cmd == "document.activate":
            return response(req, {"document_id": args["params"]["document_id"]})
        if cmd == "document.close":
            return response(req, {"document_id": args["params"].get("then_activate")})
        if cmd == "new_design":
            return response(req, {"document_id": "doc-a"})
        if cmd == "document.inspect":
            return response(
                req, {"name": "Block", "path": None, "timeline": [{"id": 17}]}
            )
        if cmd == "timeline.inspect":
            self.assertEqual(args["params"], {"feature": 17})
            return response(
                req, {"type": "import", "definition": {"file": self.import_source}}
            )
        return response(req, {"target": args.get("document", self.visible)})

    def call(self, name, /, **args):
        return self.link(
            {
                "id": 4,
                "method": "tools/call",
                "params": {"name": name, "arguments": args},
            }
        )

    def check_link(self, raw, expected):
        self.assertEqual(payload(raw)["document_id"], expected)
        self.assertEqual(
            json.loads(raw["result"]["content"][0]["text"])["document_id"], expected
        )
        self.assertEqual(self.link.linked_id, expected)

    def check_blocked(self, raw):
        self.assertFalse(failed(raw))
        self.assertIn("link_warning", payload(raw))
        if self.rows is None:
            self.assertTrue(
                failed(self.call("execute", command="document.list", params={}))
            )
            self.rows = [
                self.b
            ]  # The editor is available again. The old link is still uncertain.
        self.assertFalse(
            failed(self.call("execute", command="document.list", params={}))
        )
        for name, args in [
            ("save", {"path": "Never.sc"}),
            ("execute", {"command": "sketch.edit", "params": {"sketch": "Drawing"}}),
            ("batch", {"commands": []}),
        ]:
            before = len(self.sent)
            self.assertTrue(failed(self.call(name, **args)))
            self.assertEqual(len(self.sent), before)

    def test_legacy_open_survives_focus_change_and_explicit_one_off_target(self):
        raw = self.call("open", path=str(self.file))
        self.check_link(raw, "doc-a")
        self.assertTrue(next(args for c, args in self.sent if c == "open")["new_tab"])
        for name, args in [
            ("inspect_design", {}),
            ("execute", {"command": "sketch.edit", "params": {"sketch": "Drawing"}}),
            ("batch", {"commands": [{"command": "solid.box", "params": {}}]}),
            ("measure", {}),
            ("save", {"path": "Out.sc"}),
            ("execute", {"command": "file.save_as", "params": {"path": "New.sc"}}),
        ]:
            self.assertEqual(payload(self.call(name, **args))["target"], "doc-a")
        self.assertEqual(
            payload(self.call("save", document="doc-b", path="Other.sc"))["target"],
            "doc-b",
        )
        self.assertEqual(payload(self.call("save"))["target"], "doc-a")
        self.assertEqual(self.file.read_bytes(), b"not modified")

    def test_modern_id_is_authoritative_even_if_visible_tab_changes(self):
        self.open_reply = {"document_id": "doc-a", "background": True}
        self.check_link(
            self.call("execute", command="doc.open", params={"path": str(self.file)}),
            "doc-a",
        )
        self.assertEqual(sum(c == "document.list" for c, _ in self.sent), 1)
        self.assertEqual(payload(self.call("save"))["target"], "doc-a")

    def test_reused_dirty_design_by_path_alias(self):
        alias = self.folder / "Alias.sc"
        try:
            alias.symlink_to(self.file)
        except OSError:
            self.skipTest("symbolic links unavailable")
        self.a["dirty"] = True
        self.rows = self.opened
        self.open_reply.update(already_open=True, dirty=True, reloaded=False)
        raw = self.call("open", path=str(alias))
        self.check_link(raw, "doc-a")
        self.assertFalse(payload(raw)["reloaded"])

    def test_replacement_during_legacy_reuse_requires_explicit_relink(self):
        self.rows = [self.b, dict(self.a, document_id="old")]
        self.open_reply.update(already_open=True)
        self.check_blocked(self.call("open", path=str(self.file)))
        self.check_link(
            self.call(
                "execute", command="document.activate", params={"document_id": "doc-a"}
            ),
            "doc-a",
        )
        self.assertEqual(payload(self.call("save"))["target"], "doc-a")

    def test_failed_open_keeps_previous_identity(self):
        self.rows = self.opened
        self.check_link(self.call("new_design", name="Review"), "doc-a")
        self.open_reply = None
        self.assertTrue(failed(self.call("open", path="Missing.sc")))
        self.assertEqual(payload(self.call("save"))["target"], "doc-a")

    def test_stale_identity_cannot_be_rebound_by_matching_title_or_path(self):
        self.check_link(self.call("open", path=str(self.file)), "doc-a")
        self.rows = [self.b, dict(self.a, document_id="new-id", name="doc-a")]
        self.assertTrue(failed(self.call("save", path=str(self.file), overwrite=True)))
        self.assertFalse(any(c == "save" for c, _ in self.sent))

    def test_ambiguous_or_unavailable_fallback_does_not_guess(self):
        for rows in [
            [],
            [self.b],
            [self.a, dict(self.a, document_id="another")],
            [self.a, self.a],
            None,
        ]:
            with self.subTest(rows=rows):
                self.rows = [self.b]
                self.opened = rows
                self.check_blocked(self.call("open", path=str(self.file)))

    def test_unexpected_open_path_does_not_link(self):
        self.open_reply["path"] = "Unrelated.sc"
        self.check_blocked(self.call("open", path=str(self.file)))

    def test_numeric_tabs_and_batch_switches_are_not_stable_ids(self):
        for value in (2, "2", "", None, False):
            self.assertTrue(failed(self.call("save", document=value)))
        for command in ("doc.open", "file.new", "document.close", "document.activate"):
            self.assertTrue(failed(self.call("batch", commands=[{"command": command}])))
        self.assertFalse(self.sent)

    def test_new_then_close_with_explicit_destination_relinks(self):
        self.rows = self.opened
        self.check_link(self.call("new_design", name="Review"), "doc-a")
        self.check_link(
            self.call(
                "execute",
                command="document.close",
                params={"document_id": "doc-a", "then_activate": "doc-b"},
            ),
            "doc-b",
        )
        self.assertEqual(payload(self.call("inspect_design"))["target"], "doc-b")

    def step(self, another=False):
        block = dict(self.a, name="Block", path=None, dirty=True)
        self.opened = [self.b, block]
        if another:
            self.opened.append(dict(block, document_id="racing-tab"))
        path = str(self.folder / "Block.step")
        self.open_reply = {"path": path, "content_sha256": "d" * 64, "features": 1}
        return self.call("open", path=path)

    def test_step_identity_checks_the_new_tabs_imported_feature(self):
        self.check_link(self.step(), "doc-a")
        reads = [
            a["document"]
            for c, a in self.sent
            if c in ("timeline.inspect", "document.inspect")
        ]
        self.assertEqual(reads, ["doc-a", "doc-a"])
        self.assertEqual(payload(self.call("save"))["target"], "doc-a")

    def test_step_cannot_guess_between_two_new_tabs(self):
        self.check_blocked(self.step(another=True))

    def test_step_rejects_an_unrelated_import_or_new_feature(self):
        self.import_source = "Other.step"
        self.check_blocked(self.step())

    def test_inspection_identifies_the_pinned_design_and_a_one_off_target(self):
        self.check_link(self.call("open", path=str(self.file)), "doc-a")
        for args, key in [({}, "doc-a"), ({"document": "doc-b"}, "doc-b"), ({}, "doc-a")]:
            before = len(self.sent)
            data = payload(self.call("inspect_design", **args))
            self.assertEqual(data["target"], key)
            self.assertEqual(data["document_id"], key)
            self.assertEqual(self.sent[before:], [("inspect_design", {"document": key})])
            self.assertEqual(self.link.linked_id, "doc-a")

    def test_headless_inspection_uses_the_id_of_its_private_worker(self):
        self.link.linked = False
        self.rows = [self.a]
        self.visible = "doc-a"
        data = payload(self.call("inspect_design"))
        self.assertEqual(data["document_id"], data["target"])
        self.assertEqual(data["document_id"], "doc-a")
        self.assertIsNone(self.link.linked_id)

    def test_unbound_inspection_does_not_guess_or_pin_the_foreground_tab(self):
        data = payload(self.call("inspect_design"))
        self.assertEqual(data, {"target": "doc-b"})
        self.assertEqual(self.sent, [("inspect_design", {})])
        self.assertIsNone(self.link.linked_id)

    def test_inspection_preserves_native_numbers_and_exposes_the_id_first(self):
        text = '{"timeline":[{"id":45,"warning":"Check this edge"}],"v":1.2300000000000000001}'
        self.link.linked_id = "doc-b"

        def inspect(req, worker=None):
            raw = response(req, {})
            raw["result"]["content"][0]["text"] = text
            raw["result"]["structuredContent"] = {"result": json.loads(text)}
            return raw

        self.link.send = inspect
        result = self.call("inspect_design", document="doc-a")["result"]
        shown = result["content"][0]["text"]
        self.assertIn("1.2300000000000000001", shown)
        self.assertEqual(next(iter(json.loads(shown))), "document_id")
        self.assertEqual(json.loads(shown), result["structuredContent"]["result"])
        self.assertEqual(json.loads(shown), dict(json.loads(text), document_id="doc-a"))
        self.assertEqual(self.link.linked_id, "doc-b")

    def test_inspection_does_not_relabel_a_native_receipt_or_an_error(self):
        self.link.linked_id = "doc-a"
        for raw in [
            response({}, "no such document", True),
            response({}, {"document_id": "from-native", "timeline": []}),
            {"result": {"content": [{"type": "text", "text": "No design"}]}},
        ]:
            before = json.dumps(raw)
            self.link.send = lambda req, worker=None: raw
            self.assertEqual(json.dumps(self.call("inspect_design")), before)

    def test_headless_receipt_uses_its_own_worker(self):
        self.link.linked = False
        self.rows = [self.a]
        self.visible = "doc-a"
        raw = self.link.remember(response({}, {"path": str(self.file)}), None)
        self.assertEqual(payload(raw)["document_id"], "doc-a")
        self.assertIsNone(self.link.linked_id)


class Reopen(unittest.TestCase):
    """A second reader can check the stored file without editing a live tab."""

    def setUp(self):
        self.path = str(Path.cwd() / "Example.sc")
        self.worker, self.reader = object(), object()
        self.active = {
            "document_id": "original",
            "read_only": False,
            "path": self.path,
            "unsaved": False,
            "disk": {"len": 40, "modified_ns": "455"},
        }
        self.disk = dict(self.active, document_id="temporary", read_only=True)
        self.opened = {"features": 3, "errors": 0}
        self.req = {"id": 12}
        self.reuse = {"already_open": True, "document_id": "original"}
        self.moves = []
        self.link = Designs(self.worker, self.send, ["--headless"], Path.cwd())
        self.link.start = lambda: self.reader
        self.link.retire = self.moves.append
        self.sends = []
        self.changed = False

    def send(self, req, worker):
        args = req["params"]["arguments"]
        cmd = args["command"]
        self.sends.append(cmd)
        if worker is self.worker:
            self.assertEqual(cmd, "doc.info")
            self.assertEqual(args["document"], "original")
            if self.changed and self.sends.count("doc.info") > 1:
                return response(req, dict(self.active, unsaved=True))
            return response(req, self.active)
        self.assertIs(worker, self.reader)
        self.assertNotIn("document", args)
        if cmd == "doc.open":
            self.assertEqual(args["params"], {"read_only": True, "path": self.path})
            if self.opened is None:
                return response(req, "Could not load", True)
            return response(req, self.opened)
        self.assertEqual(cmd, "doc.info")
        return response(req, self.disk)

    def check_reuse(self, status):
        reply = self.link.verify_reuse(
            response(self.req, self.reuse), self.worker, self.path
        )
        self.assertFalse(failed(reply))
        data = payload(reply)
        self.assertEqual(data["document_id"], "original")
        self.assertTrue(data["already_open"])
        self.assertIs(self.link.active, self.worker)
        self.assertEqual(self.link.workers, [self.worker])
        self.assertEqual(data["disk_check"]["status"], status)
        self.assertEqual(self.moves, [] if status == "unsaved" else [self.reader])
        return data["disk_check"]

    def test_clean_reopen_uses_separate_reader(self):
        result = self.check_reuse("opened")
        self.assertTrue(result["read_only"])
        self.assertTrue(result["temporary"])
        self.assertEqual(result["purpose"], "verify_saved_copy")
        self.assertIn("closed it", result["note"])
        self.assertEqual(result["features"], 3)
        self.assertEqual(self.sends, ["doc.info", "doc.open", "doc.info", "doc.info"])

    def test_dirty_design_stays_open_without_a_disk_probe(self):
        self.active["unsaved"] = True
        self.check_reuse("unsaved")
        self.assertEqual(self.sends, ["doc.info"])

    def test_file_replaced_on_disk(self):
        self.disk["disk"] = {"len": 40, "modified_ns": "456"}
        self.check_reuse("unconfirmed")

    def test_unavailable_file_time_is_not_confirmation(self):
        self.disk["disk"].pop("modified_ns")
        self.check_reuse("unconfirmed")

    def test_file_removed_or_unreadable(self):
        self.opened = None
        self.check_reuse("unconfirmed")

    def test_read_only_option_was_ignored(self):
        self.disk["read_only"] = False
        self.check_reuse("unconfirmed")

    def test_failure_to_rebuild_is_visible(self):
        self.opened["errors"] = 2
        self.assertEqual(self.check_reuse("errors")["errors"], 2)

    def test_changes_during_reopen_leave_the_check_inconclusive(self):
        self.changed = True
        self.check_reuse("unconfirmed")

    def test_no_repeat_for_first_open_or_import(self):
        for path, already_open in ((self.path, False), ("Other.step", True)):
            reply = response(self.req, dict(self.reuse, already_open=already_open))
            self.assertIs(self.link.verify_reuse(reply, self.worker, path), reply)
            self.assertNotIn("disk_check", payload(reply))
        self.assertFalse(self.sends)


if __name__ == "__main__":
    unittest.main()
