import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from local_provider import new_env
from standalone import StandaloneServer

IDENTITY = {"account_id": "fixture-account", "email": "Fixture", "plan_type": "test"}


class StandaloneTests(unittest.TestCase):
    def setUp(self):
        state = TemporaryDirectory()
        self.addCleanup(state.cleanup)
        self.root = Path(state.name)
        self.app = StandaloneServer(self.root, True, 0)
        self.addCleanup(self.app.server_close)
        self.account = self.app.account
        self.app.chat.catalog = [{"id": "test-model", "efforts": ["medium"]}]

    def stage(self, name):
        path = self.root / ("sign-in-" + name)
        path.mkdir()
        return path

    def progress(self, attempt):
        self.account.progress = {"attempt_id": attempt, "status": "connecting"}

    def test_same_account_confirm_keeps_binding_and_refuses_during_turn(self):
        self.progress("first")
        self.account.finish("first", self.stage("first"), IDENTITY)
        generation = self.account.generation
        chat = self.app.chat.create(
            {
                "provider": "codex",
                "connection_id": self.account.connection_id,
                "connection_generation": generation,
                "model": "test-model",
                "effort": "medium",
            }
        )
        self.progress("again")
        self.account.finish("again", self.stage("again"), IDENTITY)
        row = self.app.chat.rows[chat["id"]]["conversation"]
        row["active_message_id"] = "in-flight"
        with self.assertRaisesRegex(ValueError, "provider_connection_busy"):
            self.app.providers("POST", ["codex", "attempts", "again", "confirm"], {})
        row["active_message_id"] = None
        confirmed = self.app.providers(
            "POST", ["codex", "attempts", "again", "confirm"], {}
        )
        self.assertEqual(confirmed["status"], "connected")
        self.assertEqual(self.account.generation, generation)
        self.assertFalse((self.root / "sign-in-again").exists())

    def test_known_account_guard_survives_unavailable_identity_probe(self):
        self.progress("first")
        self.account.finish("first", self.stage("first"), IDENTITY)
        self.account.identity = None
        self.account.fixture = False
        (self.account.profile / "auth.json").write_text("fixture", encoding="utf-8")
        self.progress("again")
        stage = self.stage("again")
        other = {**IDENTITY, "account_id": "different"}
        self.account.finish("again", stage, other)
        self.assertEqual(self.account.progress["code"], "provider_account_mismatch")
        self.assertEqual((self.account.profile / "auth.json").read_text(), "fixture")
        self.account.cleanup_stage(stage)

    def test_provider_environment_excludes_ambient_credentials(self):
        with patch.dict(
            os.environ, {"GITHUB_TOKEN": "fixture", "OPENAI_API_KEY": "fixture"}
        ):
            env = new_env(self.account.profile)
        self.assertNotIn("GITHUB_TOKEN", env)
        self.assertNotIn("OPENAI_API_KEY", env)
        self.assertEqual(env["CODEX_HOME"], str(self.account.profile))

    def test_refused_native_isolation_blocks_sign_in_before_starting_a_helper(self):
        self.app.chat.native_available = False
        with patch.object(self.account, "begin") as begin:
            with self.assertRaisesRegex(ValueError, "provider_connection_unavailable"):
                self.app.providers("POST", ["attempts"], {"provider": "codex"})
            begin.assert_not_called()
