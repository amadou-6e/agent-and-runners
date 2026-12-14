import io
import json
from pathlib import Path
import subprocess
import unittest
from contextlib import redirect_stdout, redirect_stderr
from unittest.mock import patch
from uuid import UUID

from native_chat import completed_turn, main


THREAD = UUID("9a0d4c46-9eb3-4f99-9998-7afeca7168c3")


def successful_output(text: str) -> str:
    return "\n".join(map(json.dumps, [
        {"type": "thread.started", "thread_id": str(THREAD)},
        {"type": "item.completed", "item": {"type": "agent_message", "text": text}},
        {"type": "turn.completed"},
    ]))


class NativeChatTests(unittest.TestCase):
    def test_terminal_starts_then_resumes_same_thread(self):
        output = io.StringIO()
        receipts = [
            subprocess.CompletedProcess([], 0, successful_output("First"), ""),
            subprocess.CompletedProcess([], 0, successful_output("Second"), ""),
        ]
        with (
            patch("builtins.input", side_effect=["--help", "Follow up", "/exit"]),
            patch("native_chat.subprocess.run", side_effect=receipts) as run,
            redirect_stdout(output),
        ):
            self.assertEqual(main(["--workspace", str(Path.cwd())]), 0)
        first, second = run.call_args_list
        self.assertEqual(first.args[0][-1:], ["-"])
        self.assertNotIn("resume", first.args[0])
        self.assertIn("read-only", first.args[0])
        self.assertEqual(first.kwargs["input"], "--help")
        self.assertEqual(second.args[0][-3:], ["resume", str(THREAD), "-"])
        self.assertIn(str(Path.cwd().resolve()), second.args[0])
        self.assertEqual(second.kwargs["input"], "Follow up")
        self.assertIn(f"--resume {THREAD}", output.getvalue())
        self.assertIn("Codex: Second", output.getvalue())

    def test_failed_turn_is_not_replayed_or_printed(self):
        output, error = io.StringIO(), io.StringIO()
        receipt = subprocess.CompletedProcess([], 1, successful_output("partial"), "provider stderr")
        with (
            patch("builtins.input", side_effect=["Start"]),
            patch("native_chat.subprocess.run", return_value=receipt) as run,
            redirect_stdout(output),
            redirect_stderr(error),
        ):
            self.assertEqual(main(["--resume", str(THREAD)]), 1)
        run.assert_called_once()
        self.assertNotIn("partial", output.getvalue())
        self.assertNotIn("provider stderr", error.getvalue())

    def test_unconfirmed_or_mismatched_response_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "different thread"):
            completed_turn(successful_output("answer"), UUID(int=1))
        with self.assertRaisesRegex(ValueError, "confirmed answer"):
            completed_turn(successful_output("partial").rsplit("\n", 1)[0], THREAD)
