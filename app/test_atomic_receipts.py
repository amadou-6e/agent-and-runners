"""Exercise atomic receipt writes near real filesystem filename/path limits."""

import json
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import patch
from uuid import uuid4

sys.path.insert(0, str(Path(__file__).parent / "_runner" / "src"))
from laomedo.agents.agents.base.utils import _json
from laomedo.agents.agents.base.agent import BaseAgent
from laomedo.agents.errors import RunnerError
from laomedo.agents.workspaces.utils import _hash_tree
from laomedo.agents.workspaces.cleanup import remove_owned_tree
from laomedo.agents.workspaces.skills.errors import WorkspaceSkillError
from laomedo._paths import filesystem_path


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
            legacy_failed = False
            try:
                legacy.write_text("{}", encoding="utf-8")
            except OSError:
                legacy_failed = True
            if os.name == "nt":
                import winreg
                with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r"SYSTEM\CurrentControlSet\Control\FileSystem") as key:
                    long_paths = winreg.QueryValueEx(key, "LongPathsEnabled")[0]
                if not long_paths:
                    self.assertTrue(legacy_failed, "This Windows regression must reproduce the old failure")
            else:
                self.assertTrue(legacy_failed, "The legacy name exceeds the POSIX component limit")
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

    def test_completed_workspace_snapshot_at_reported_windows_depth(self):
        """Keep the completed workspace and integrity checks at a 193-char run root."""
        with TemporaryDirectory() as temporary:
            state = Path(temporary).resolve()
            root = state / ("r" * (193 - len(str(state)) - 1))
            self.assertEqual(len(str(root)), 193)
            workspace = root / "workspace"
            (workspace / ".agents" / "skills").mkdir(parents=True)
            (workspace / "answer.txt").write_text("ORBIT_OK", encoding="utf-8")
            canonical = root / "canonical"
            canonical.mkdir()
            (canonical / "README.md").write_text("immutable source", encoding="utf-8")
            (root / "store").mkdir()
            sentinel = root / "store" / "sentinel.txt"
            sentinel.write_text("STORE-ORIGINAL", encoding="utf-8")
            record = {"skills": [], "source_hash": _hash_tree(canonical)}
            agent = SimpleNamespace(state=state, git_workspace=False)
            agent._verify_protected_mounts = lambda folder, value: BaseAgent._verify_protected_mounts(agent, folder, value)
            digest = BaseAgent._freeze_workspace(agent, root, record)
            self.assertEqual(digest, _hash_tree(workspace))
            self.assertEqual((root / "post-run" / "answer.txt").read_text(), "ORBIT_OK")
            self.assertTrue((root / "post-run" / ".agents" / "skills").is_dir())
            self.assertFalse(list(root.glob(".p-*")))
            nested = Path("src/components/button/deeper-module-directory/retained-output.txt")
            self.assertGreater(len(str(root / "post-run" / nested)), 260)
            output = filesystem_path(workspace / nested)
            output.parent.mkdir(parents=True)
            output.write_text("retained follow-up", encoding="utf-8")
            digest = BaseAgent._freeze_workspace(agent, root, record)
            self.assertEqual(digest, _hash_tree(workspace))
            self.assertEqual(filesystem_path(root / "post-run" / nested).read_text(), "retained follow-up")
            # A second successful save exercises removal of a deep old snapshot.
            output.write_text("updated follow-up", encoding="utf-8")
            BaseAgent._freeze_workspace(agent, root, record)
            self.assertEqual(filesystem_path(root / "post-run" / nested).read_text(), "updated follow-up")
            self.assertFalse(list(root.glob(".p-*")))
            sentinel.write_text("changed", encoding="utf-8")
            with self.assertRaisesRegex(RunnerError, "protected_mount_changed"):
                BaseAgent._freeze_workspace(agent, root, record)
            remove_owned_tree(root, state)

    def test_deep_cleanup_still_refuses_state_root_and_unrelated_paths(self):
        """Extended filesystem syntax must preserve the cleanup ownership fence."""
        with TemporaryDirectory() as temporary:
            parent = Path(temporary).resolve()
            state = parent / "state"
            state.mkdir()
            unrelated = parent / "unrelated"
            unrelated.mkdir()
            marker = unrelated / "keep.txt"
            marker.write_text("keep", encoding="utf-8")
            for path in [state, unrelated]:
                with self.assertRaisesRegex(WorkspaceSkillError, "cleanup_path_outside_run_state"):
                    remove_owned_tree(path, state)
            self.assertEqual(marker.read_text(), "keep")


if __name__ == "__main__":
    unittest.main()
