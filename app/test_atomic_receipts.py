"""Exercise atomic receipt writes near real filesystem filename/path limits."""

import json
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from uuid import uuid4

sys.path.insert(0, str(Path(__file__).parent / "_runner" / "src"))
from laomedo.agents.agents.base.utils import _json


class AtomicReceiptTests(unittest.TestCase):
    """Use actual filesystem operations rather than just asserting a filename."""

    def test_receipt_at_windows_path_or_posix_filename_limit(self):
        """A valid final receipt must not fail because its staging name is longer."""
        with TemporaryDirectory() as temporary:
            parent = Path(temporary).resolve()
            if os.name == "nt":
                # The reported activity receipt is 253 characters; its previous
                # basename-plus-suffix staging path was 294 characters.
                padding = 211 - len(str(parent)) - 1
                self.assertGreater(padding, 0)
                parent = parent / ("d" * padding)
                parent.mkdir()
                name = str(uuid4()) + ".json"
                self.assertEqual(len(str(parent / name)), 253)
            else:
                # Also reproduce the same bug with a valid POSIX filename.
                name = "r" * 235 + ".json"
            target = parent / name
            unrelated = parent / "unrelated.json"
            unrelated.write_text('{"preserved":true}', encoding="utf-8")
            legacy = target.with_name(target.name + ".pending-" + uuid4().hex)
            try:
                legacy.write_text("{}", encoding="utf-8")
            except OSError:
                pass  # The legacy implementation fails on this environment.
            _json(target, {"status": "running", "known": None})
            _json(target, {"status": "completed", "known": 3})
            self.assertEqual(json.loads(target.read_text()), {"status": "completed", "known": 3})
            self.assertEqual(json.loads(unrelated.read_text()), {"preserved": True})
            self.assertFalse(list(parent.glob(".pending-*")))

    def test_transient_windows_replace_lock_still_retries_atomically(self):
        """Preserve the existing retry behavior for readers holding a Windows file."""
        with TemporaryDirectory() as temporary:
            target = Path(temporary) / "receipt.json"
            _json(target, {"status": "old"})
            replace = os.replace
            calls = 0

            def transient(source, destination):
                nonlocal calls
                calls += 1
                if calls < 3:
                    self.assertEqual(json.loads(target.read_text()), {"status": "old"})
                    raise PermissionError("test transient reader lock")
                return replace(source, destination)

            with patch("laomedo.agents.agents.base.utils.os.replace", side_effect=transient):
                _json(target, {"status": "new"})
            self.assertEqual(calls, 3)
            self.assertEqual(json.loads(target.read_text()), {"status": "new"})
            self.assertFalse(list(target.parent.glob(".pending-*")))


if __name__ == "__main__":
    unittest.main()
