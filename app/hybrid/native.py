"""Bounded, tool-disabled native operations using external subscription profiles."""

import hashlib
import json
import os
import subprocess
import tempfile
import threading
import time

from filelock import FileLock, Timeout

from .settings import INHERITED_ENV, OUTPUT_LIMIT


class NativeRunner:
    """Own only child processes started by this hybrid service, never provider login."""

    def __init__(self, settings):
        """Bind validated operator settings and initialize owned-process tracking."""
        self.settings = settings
        self.children = set()
        self.lock = threading.RLock()
        self.closed = False

    def lease(self, profile):
        """Return a nonwaiting cross-process lease shared by hybrid users of a profile."""
        key = hashlib.sha256(
            os.path.normcase(str(profile.directory)).encode()
        ).hexdigest()
        return FileLock(self.settings.lease_directory / (key + ".lock"), timeout=0)

    def environment(self, profile):
        """Inherit runtime necessities only; exclude API keys, plugins and billing overrides."""
        env = {
            key: value
            for key, value in os.environ.items()
            if key.upper() in INHERITED_ENV
        }
        env["CODEX_HOME" if profile.provider == "codex" else "CLAUDE_CONFIG_DIR"] = str(
            profile.directory
        )
        return env

    def credential_file(self, profile):
        """Locate the native file without reading it into a public response."""
        return profile.directory / (
            "auth.json" if profile.provider == "codex" else ".credentials.json"
        )

    def identity(self, profile):
        """Check native subscription login and hash account metadata under the caller's lease.

        Status is a local native-client check. Actual provider acceptance is established
        by a subsequent model request, not by this cached status or identity metadata.
        """
        if not self.credential_file(profile).is_file():
            raise ValueError("hybrid_profile_signed_out")
        if self.credential_file(profile).resolve().parent != profile.directory:
            raise ValueError("hybrid_profile_location_changed")
        args = (
            ["login", "status"]
            if profile.provider == "codex"
            else ["auth", "status", "--json"]
        )
        try:
            result = subprocess.run(
                [str(profile.executable), *args],
                env=self.environment(profile),
                cwd=profile.directory,
                capture_output=True,
                timeout=15,
                encoding="utf-8",
            )
            if result.returncode:
                raise ValueError("hybrid_profile_signed_out")
            if profile.provider == "codex":
                if "chatgpt" not in (result.stdout + result.stderr).lower():
                    raise ValueError("hybrid_profile_requires_subscription")
                # Identity metadata only; opaque token values are never exported or modified.
                account = json.loads(
                    self.credential_file(profile).read_text(encoding="utf-8")
                )["tokens"]["account_id"]
            else:
                status = json.loads(result.stdout)
                if (
                    status.get("loggedIn") is not True
                    or status.get("authMethod") != "claude.ai"
                ):
                    raise ValueError("hybrid_profile_requires_subscription")
                account = [status.get("email"), status.get("orgId")]
                if not account[0]:
                    raise ValueError("hybrid_profile_identity_unavailable")
            if not account:
                raise ValueError("hybrid_profile_identity_unavailable")
            return hashlib.sha256(
                json.dumps(account, sort_keys=True).encode()
            ).hexdigest()
        except (
            OSError,
            KeyError,
            TypeError,
            json.JSONDecodeError,
            subprocess.SubprocessError,
        ):
            raise ValueError("hybrid_profile_unavailable") from None

    def execute(self, profile, question, history, on_start):
        """Run one bounded real turn; the caller holds its profile lease and identity pin.

        Recent app history is replayed as context. This is not a native thread resume.
        Temporary output is size-limited, never logged, and removed after collection.
        """
        prompt = (
            "Text-only chat. Do not use tools, files or the web. Recent conversation:\n"
            + json.dumps(history[-8:])[-30000:]
            + "\nCurrent user message:\n"
            + question
        )
        if profile.provider == "codex":
            args = [
                "exec",
                "--ephemeral",
                "--ignore-user-config",
                "--ignore-rules",
                "--skip-git-repo-check",
                "--sandbox",
                "read-only",
                "--disable",
                "shell_tool",
                "--disable",
                "apps",
                "--disable",
                "plugins",
                "-c",
                'web_search="disabled"',
                "-c",
                'model_provider="openai"',
                "-c",
                'forced_login_method="chatgpt"',
                "-m",
                profile.model,
                "-c",
                "model_reasoning_effort=" + json.dumps(profile.effort),
                "-",
            ]
        else:
            args = [
                "-p",
                "--tools",
                "",
                "--strict-mcp-config",
                "--mcp-config",
                '{"mcpServers":{}}',
                "--setting-sources",
                "",
                "--output-format",
                "text",
                "--no-session-persistence",
                "--model",
                profile.model,
                "--effort",
                profile.effort,
            ]
        child = None
        with tempfile.TemporaryDirectory(
            prefix="hybrid-chat-"
        ) as workspace, tempfile.TemporaryFile() as output:
            try:
                with self.lock:
                    if self.closed:
                        raise ValueError("hybrid_closed")
                    child = subprocess.Popen(
                        [str(profile.executable), *args],
                        stdin=subprocess.PIPE,
                        stdout=output,
                        stderr=subprocess.DEVNULL,
                        env=self.environment(profile),
                        cwd=workspace,
                        creationflags=(
                            subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0
                        ),
                    )
                    self.children.add(child)
                on_start(child)
                deadline = time.monotonic() + self.settings.timeout_seconds

                def write_prompt():
                    """Feed stdin independently so a nonreading child cannot defeat timeout."""
                    try:
                        child.stdin.write(prompt.encode("utf-8"))
                    except (OSError, ValueError):
                        pass  # The polling thread reports cancellation or process failure.
                    finally:
                        try:
                            child.stdin.close()
                        except (OSError, ValueError):
                            pass

                writer = threading.Thread(target=write_prompt, daemon=True)
                writer.start()
                while child.poll() is None:
                    if (
                        time.monotonic() >= deadline
                        or os.fstat(output.fileno()).st_size > OUTPUT_LIMIT
                    ):
                        raise ValueError("hybrid_turn_limit")
                    time.sleep(0.05)
                if child.returncode or os.fstat(output.fileno()).st_size > OUTPUT_LIMIT:
                    raise ValueError("hybrid_native_request_failed")
                output.seek(0)
                answer = output.read(OUTPUT_LIMIT + 1).decode("utf-8").strip()
                if not answer:
                    raise ValueError("hybrid_empty_reply")
                return "".join(
                    character
                    for character in answer
                    if character.isprintable() or character in "\n\t"
                )
            except (OSError, UnicodeError):
                raise ValueError("hybrid_native_request_failed") from None
            finally:
                if child:
                    if child.poll() is None:
                        child.kill()
                    child.wait(timeout=5)
                    if "writer" in locals():
                        writer.join(timeout=5)
                    with self.lock:
                        self.children.discard(child)

    def close(self):
        """Stop and wait for owned native children; never log out external accounts."""
        with self.lock:
            self.closed = True
            children = list(self.children)
        for child in children:
            if child.poll() is None:
                child.kill()
            child.wait(timeout=5)
