"""Guard open drawing identity while preserving the launch folder and explicit destinations."""

import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from session_paths import arguments
from solid_documents import Designs, default_path, equivalent


class DrawingPaths(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.base = Path(tmp.name).resolve()
        self.source = self.base / "Existing.sc"
        self.source.write_bytes(b"project")
        self.rows = [
            {
                "document_id": "a",
                "name": "Title",
                "path": str(self.source),
                "dirty": False,
            },
            {"document_id": "b", "name": "Title", "dirty": True},
        ]

    def test_every_sketch_filename_is_anchored_only_once(self):
        for cmd in (
            "insert_dxf",
            "insert_svg",
            "insert_airfoil",
            "drawing_bounds",
            "export_dxf",
            "export_svg",
        ):
            with self.subTest(cmd=cmd):
                data = {"path": "Art/File", "text": "leave this content alone"}
                req = {"command": "sketch." + cmd, "params": data}
                ready = arguments(self.base, "solid", "execute", req)
                self.assertEqual(
                    ready["params"], dict(data, path=str(self.base / "Art/File"))
                )
                self.assertEqual(data["path"], "Art/File")
                self.assertEqual(ready, arguments(self.base, "solid", "execute", ready))
                batch = arguments(self.base, "solid", "batch", {"commands": [req]})
                self.assertEqual(batch["commands"], [ready])

    def test_existing_absolute_and_non_file_values(self):
        for path in (
            str(self.base.parent / "Outside.dxf"),
            "https://example.invalid/Plan",
            "-",
            None,
        ):
            action = {"command": "sketch.insert_dxf", "params": {"path": path}}
            self.assertEqual(arguments(self.base, "solid", "execute", action), action)
        for name in ("sketch.curve", "sketch.inspect", "solid.sweep"):
            action = {"command": name, "params": {"path": "edge-1"}}
            self.assertEqual(arguments(self.base, "solid", "execute", action), action)

    def test_save_refuses_aliases_of_another_open_file(self):
        symlink = self.base / "Alias.sc"
        symlink.symlink_to(self.source.name)
        hardlink = self.base / "Hard link.sc"
        os.link(self.source, hardlink)
        for filename in (self.source, symlink, hardlink):
            self.assertTrue(equivalent(str(self.source), str(filename)))
            with self.assertRaisesRegex(ValueError, "already open"):
                Designs.check_destination(self.rows, str(filename), "b")
            Designs.check_destination(self.rows, str(filename), "a")
        self.assertEqual(self.source.read_bytes(), b"project")
        other = self.base / "Closed.sc"
        other.write_bytes(b"closed")
        Designs.check_destination(self.rows, str(other), "b")

    def test_a_missing_backing_file_is_still_assigned_to_its_tab(self):
        self.source.unlink()
        with self.assertRaisesRegex(ValueError, "already open"):
            Designs.check_destination(self.rows, str(self.source), "b")
        self.assertEqual(
            default_path(self.base, "Existing", [str(self.source)]),
            str(self.base / "Existing 2.sc"),
        )

    def test_active_document_is_pinned_before_a_linked_save(self):
        sent = []
        designs = Designs(
            None, lambda req, worker: sent.append(req), [], self.base, linked=True
        )
        state = {"active_document_id": "a", "documents": self.rows}
        with patch.object(designs, "probe", return_value=state):
            for target in ("Title", "missing", "", None):
                with self.assertRaises(ValueError):
                    designs.save({}, None, {"document": target}, None, {})
            self.assertFalse(sent)
            designs.save(
                {"id": 1, "method": "tools/call", "params": {"name": "save"}},
                None,
                {},
                None,
                {},
            )
        self.assertEqual(sent[0]["params"]["arguments"]["document"], "a")

    def test_changing_design_in_a_batch_cannot_reuse_its_prior_identity(self):
        designs = Designs(None, None, [], self.base, linked=True)
        write = {
            "command": "file.save",
            "params": {"path": str(self.source), "overwrite": True},
        }
        state = {"active_document_id": "a", "documents": self.rows}
        with patch.object(designs, "probe", return_value=state):
            designs.check_batch_destinations(None, {"commands": [write]})
            for cmd in (
                "file.new",
                "doc.open",
                "doc.recover",
                "document.activate",
                "document.close",
            ):
                with self.assertRaisesRegex(ValueError, "already open"):
                    designs.check_batch_destinations(
                        None, {"commands": [{"command": cmd}, write]}
                    )


if __name__ == "__main__":
    unittest.main()
