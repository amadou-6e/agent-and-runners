import json
from pathlib import Path
import subprocess
import unittest
from unittest.mock import patch
from uuid import UUID

from codex_backend import completed_turn, run_turn


THREAD = UUID("9a0d4c46-9eb3-4f99-9998-7afeca7168c3")


def successful_output(text: str) -> str:
    return "\n".join(map(json.dumps, [
        {"type": "thread.started", "thread_id": str(THREAD)},
        {"type": "item.completed", "item": {"type": "agent_message", "text": text}},
        {"type": "turn.completed"},
    ]))


class CodexBackendTests(unittest.TestCase):
    def test_start_then_resume_sends_prompts_over_stdin(self):
        receipts = [
            subprocess.CompletedProcess([], 0, successful_output("First"), ""),
            subprocess.CompletedProcess([], 0, successful_output("Second"), ""),
        ]
        with patch("codex_backend.subprocess.run", side_effect=receipts) as run:
            thread, answer = run_turn("--help", None, Path.cwd())
            self.assertEqual((thread, answer), (str(THREAD), "First"))
            self.assertEqual(run_turn("Follow up", thread, Path.cwd()), (thread, "Second"))
        first, second = run.call_args_list
        self.assertEqual(first.args[0][-1:], ["-"])
        self.assertNotIn("resume", first.args[0])
        self.assertIn("read-only", first.args[0])
        self.assertEqual(first.kwargs["input"], "--help")
        self.assertEqual(second.args[0][-3:], ["resume", str(THREAD), "-"])

    def test_failed_process_rejects_partial_output(self):
        receipt = subprocess.CompletedProcess([], 1, successful_output("partial"), "")
        with patch("codex_backend.subprocess.run", return_value=receipt):
            with self.assertRaisesRegex(ValueError, "exited with status 1"):
                run_turn("Start", None, Path.cwd())

    def test_unconfirmed_or_mismatched_response_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "different thread"):
            completed_turn(successful_output("answer"), UUID(int=1))
        with self.assertRaisesRegex(ValueError, "confirmed answer"):
            completed_turn(successful_output("partial").rsplit("\n", 1)[0], THREAD)
