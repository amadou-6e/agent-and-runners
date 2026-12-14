"""Translate local Codex CLI turns into chat backend receipts."""

import json
from pathlib import Path
import subprocess
from uuid import UUID


def completed_turn(output: str, expected_thread: UUID | None) -> tuple[UUID, str]:
    thread = expected_thread
    answer = ""
    completed = False
    try:
        for line in output.splitlines():
            if not line.strip():
                continue
            event = json.loads(line)
            match event["type"]:
                case "thread.started":
                    reported_thread = UUID(event["thread_id"])
                    if thread is not None and thread != reported_thread:
                        raise ValueError("Codex returned a different thread.")
                    thread = reported_thread
                case "item.completed":
                    item = event["item"]
                    if item["type"] == "agent_message":
                        answer = item["text"]
                case "turn.completed":
                    completed = True
                case "turn.failed":
                    raise ValueError("Codex reported a failed turn.")
    except (AttributeError, KeyError, TypeError, json.JSONDecodeError):
        raise ValueError("Codex returned invalid turn output.") from None
    # Keep model-provided control characters out of the terminal.
    if not isinstance(answer, str):
        raise ValueError("Codex returned invalid answer text.")
    safe_answer = "".join(
        character
        for character in answer
        if character.isprintable() or character in "\n\t"
    )
    if not completed or thread is None or not safe_answer.strip():
        raise ValueError("Codex did not return a confirmed answer.")
    return thread, safe_answer


def run_turn(prompt: str, thread: str | None, workspace: Path) -> tuple[str, str]:
    command = [
        "codex", "-a", "never", "exec", "--ignore-user-config",
        "--sandbox", "read-only", "--cd", str(workspace.resolve()),
        "--skip-git-repo-check", "--json",
    ]
    if thread is not None:
        command.extend(["resume", thread])
    result = subprocess.run(
        [*command, "-"],
        input=prompt,
        encoding="utf-8",
        capture_output=True,
        check=False,
    )
    if result.returncode:
        raise ValueError(f"Codex exited with status {result.returncode}.")
    new_thread, answer = completed_turn(result.stdout, UUID(thread) if thread else None)
    return str(new_thread), answer
