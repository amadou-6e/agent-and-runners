"""Use the local Codex CLI as a standalone terminal chat."""

import argparse
import json
from pathlib import Path
import subprocess
import sys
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


def run_turn(prompt: str, thread: UUID | None, workspace: Path) -> tuple[UUID, str]:
    command = [
        "codex", "-a", "never", "exec", "--ignore-user-config",
        "--sandbox", "read-only", "--cd", str(workspace.resolve()),
        "--skip-git-repo-check", "--json",
    ]
    if thread is not None:
        command.extend(["resume", str(thread)])
    result = subprocess.run(
        [*command, "-"],
        input=prompt,
        encoding="utf-8",
        capture_output=True,
        check=False,
    )
    if result.returncode:
        raise ValueError(f"Codex exited with status {result.returncode}.")
    return completed_turn(result.stdout, thread)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--resume", type=UUID, metavar="THREAD_ID")
    parser.add_argument("--workspace", type=Path, default=Path.cwd())
    options = parser.parse_args(argv)
    if not options.workspace.is_dir():
        parser.error("--workspace must be an existing directory")
    thread = options.resume
    print("Agent and Runners (Codex). Enter /exit to quit.")
    while True:
        try:
            prompt = input("You: ")
            if prompt.strip() == "/exit":
                return 0
            if not prompt.strip():
                continue
            new_thread, answer = run_turn(prompt, thread, options.workspace)
        except EOFError:
            return 0
        except KeyboardInterrupt:
            print("\nInterrupted. Check Codex history for the last turn.", file=sys.stderr)
            return 130
        except FileNotFoundError:
            print("Codex or the workspace is unavailable. Check PATH and --workspace.", file=sys.stderr)
            return 1
        except (OSError, ValueError) as error:
            print(f"Chat paused: {error} Check Codex history before retrying.", file=sys.stderr)
            return 1
        if thread is None:
            print(f"Resume this chat with --resume {new_thread}")
        thread = new_thread
        print(f"Codex: {answer}")


if __name__ == "__main__":
    raise SystemExit(main())
