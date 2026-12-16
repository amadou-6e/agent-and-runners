"""Use the extracted native sign-in helper with an app-owned Codex profile."""

import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
from tempfile import mkdtemp
from threading import RLock, Thread
import time
from uuid import uuid4

HELPER = Path(__file__).parent / "docker/codex-acp/native-login.mjs"
DEVICE_URL = "https://auth.openai.com/codex/device"
PENDING = {"connecting", "verifying", "awaiting_confirmation"}


def new_env(profile: Path) -> dict[str, str]:
    inherited = {
        "PATH",
        "PATHEXT",
        "SYSTEMROOT",
        "WINDIR",
        "COMSPEC",
        "TEMP",
        "TMP",
        "HOME",
        "USERPROFILE",
        "APPDATA",
        "LOCALAPPDATA",
        "LANG",
        "LC_ALL",
    }
    return {
        **{key: value for key, value in os.environ.items() if key.upper() in inherited},
        "CODEX_HOME": str(profile),
    }


def account_fingerprint(identity: dict) -> str:
    return hashlib.sha256(identity["account_id"].encode()).hexdigest()


class ProviderAccount:
    def __init__(self, state: Path, fixture: bool):
        self.state = state
        self.fixture = fixture
        self.profile = state / "codex"
        self.profile.mkdir(parents=True, mode=0o700, exist_ok=True)
        self.lock = RLock()
        self.progress = None
        self.device = None
        self.replacement = None
        self.candidate = None
        self.child = None
        self.metadata = state / "connection.json"
        saved = (
            json.loads(self.metadata.read_text(encoding="utf-8"))
            if self.metadata.is_file()
            else {}
        )
        self.generation = saved.get("generation", 1)
        self.connection_id = saved.get("id", str(uuid4()))
        self.fingerprint = saved.get("account_fingerprint")
        self.identity = None
        self.executable = None

    def configure(self, executable):
        self.executable = executable
        if executable and (self.profile / "auth.json").is_file():
            try:
                identity = self.helper("identity")
                if self.fingerprint == account_fingerprint(identity):
                    self.identity = identity
            except (OSError, ValueError, subprocess.SubprocessError):
                pass

    def helper_env(self, profile):
        return {**new_env(profile), "AGENT_AND_RUNNERS_CODEX": self.executable}

    def save_metadata(self):
        temporary = self.metadata.with_suffix(".tmp")
        temporary.write_text(
            json.dumps(
                {
                    "id": self.connection_id,
                    "generation": self.generation,
                    "account_fingerprint": self.fingerprint,
                }
            ),
            encoding="utf-8",
        )
        temporary.replace(self.metadata)

    def helper(self, method):
        result = subprocess.run(
            ["node", str(HELPER), method],
            cwd=self.profile,
            env=self.helper_env(self.profile),
            capture_output=True,
            encoding="utf-8",
            timeout=40,
            check=True,
        )
        return json.loads(result.stdout)

    def catalog(self):
        if self.fixture:
            return [{"id": "fixture-model", "efforts": ["medium"]}]
        return self.helper("models")["models"]

    def connections(self):
        with self.lock:
            retained = not self.fixture and (self.profile / "auth.json").is_file()
            if not self.identity and not retained:
                return []
            return [
                {
                    "provider": "codex",
                    "method": "chatgpt_plan_oauth",
                    "connection_id": self.connection_id,
                    "generation": self.generation,
                    "label": (
                        self.identity["email"] if self.identity else "Codex account"
                    ),
                    "lifecycle": "connected",
                    "auth_state": "ready" if self.identity else "unavailable",
                }
            ]

    def begin(self, provider: str):
        if provider != "codex":
            raise ValueError("provider_connection_unavailable")
        with self.lock:
            if self.progress and self.progress["status"] in PENDING:
                raise ValueError("provider_login_in_progress")
            attempt_id = str(uuid4())
            self.device = self.replacement = self.candidate = None
            self.progress = {
                "attempt_id": attempt_id,
                "provider": "codex",
                "status": "connecting",
                "connection_id": None,
                "code": None,
            }
            Thread(target=self.login, args=(attempt_id,), daemon=True).start()
            return self.attempt(attempt_id)

    def current(self, attempt_id):
        return self.progress and self.progress["attempt_id"] == attempt_id

    def attempt(self, attempt_id):
        with self.lock:
            if not self.current(attempt_id):
                raise ValueError("provider_login_expired")
            return {
                "progress": self.progress.copy(),
                "authorization_url": DEVICE_URL if self.device else None,
                "user_code": self.device,
                "replacement_account": self.replacement,
            }

    def login(self, attempt_id):
        child = None
        stage = None
        try:
            stage = Path(mkdtemp(prefix="sign-in-", dir=self.state))
            if self.fixture:
                with self.lock:
                    if (
                        not self.current(attempt_id)
                        or self.progress["status"] != "connecting"
                    ):
                        return
                    self.device = "DEMO-CODE"
                time.sleep(5)
                self.finish(
                    attempt_id,
                    stage,
                    {
                        "email": "Fixture Codex",
                        "account_id": "fixture",
                        "plan_type": "test",
                    },
                )
                return
            with self.lock:
                if (
                    not self.current(attempt_id)
                    or self.progress["status"] != "connecting"
                ):
                    return
                child = subprocess.Popen(
                    ["node", str(HELPER), "login"],
                    cwd=stage,
                    env=self.helper_env(stage),
                    stdin=subprocess.PIPE,
                    stdout=subprocess.PIPE,
                    stderr=subprocess.DEVNULL,
                    encoding="utf-8",
                )
                self.child = child
            for line in child.stdout:
                event = json.loads(line)
                with self.lock:
                    if (
                        not self.current(attempt_id)
                        or self.progress["status"] != "connecting"
                    ):
                        break
                    if (
                        event.get("type") == "device"
                        and event.get("authorization_url") == DEVICE_URL
                    ):
                        code = event.get("user_code")
                        if isinstance(code, str) and re.fullmatch(
                            r"[A-Z0-9]{2,16}(?:-[A-Z0-9]{2,16})?", code
                        ):
                            self.device = code
                    elif event.get("type") == "identity":
                        self.finish(attempt_id, stage, event)
            child.wait(timeout=10)
        except (OSError, ValueError, subprocess.SubprocessError):
            pass
        finally:
            if child is not None and child.poll() is None:
                try:
                    child.kill()
                    child.wait(timeout=3)
                except (OSError, subprocess.TimeoutExpired):
                    pass
            with self.lock:
                if self.child is child:
                    self.child = None
                if self.current(attempt_id) and self.progress["status"] == "connecting":
                    self.device = None
                    self.progress["status"] = "failed"
                if stage is not None and stage != self.candidate:
                    self.cleanup_stage(stage)

    def finish(self, attempt_id, stage, identity):
        with self.lock:
            if not self.current(attempt_id) or self.progress["status"] != "connecting":
                return
            self.device = None
            if self.identity or (self.profile / "auth.json").is_file():
                # Reauthentication only replaces the same identity.
                if self.fingerprint != account_fingerprint(identity):
                    self.progress.update(
                        status="failed", code="provider_account_mismatch"
                    )
                    return
                self.candidate = stage
                self.replacement = {
                    key: identity[key] for key in ("email", "account_id", "plan_type")
                }
                self.progress["status"] = "awaiting_confirmation"
            else:
                self.activate(stage, identity)

    def activate(self, stage, identity):
        if not self.fixture:
            os.replace(stage / "auth.json", self.profile / "auth.json")
        self.identity = identity
        if self.fingerprint is None:
            self.generation += 1
        self.fingerprint = account_fingerprint(identity)
        self.save_metadata()
        self.candidate = self.replacement = None
        self.progress.update(status="connected", connection_id=self.connection_id)
        self.cleanup_stage(stage)

    def cleanup_stage(self, stage):
        resolved = stage.resolve()
        if resolved.parent != self.state.resolve() or not resolved.name.startswith(
            "sign-in-"
        ):
            raise ValueError("provider_request_refused")
        try:
            shutil.rmtree(resolved)
        except OSError:
            # A locked staging path must not misreport a committed sign-in.
            return False
        return True

    def confirm(self, attempt_id):
        with self.lock:
            if (
                not self.current(attempt_id)
                or self.progress["status"] != "awaiting_confirmation"
            ):
                raise ValueError("provider_confirmation_changed")
            self.activate(self.candidate, self.replacement)
            return self.progress.copy()

    def cancel(self, attempt_id):
        with self.lock:
            if not self.current(attempt_id):
                raise ValueError("provider_login_expired")
            if self.progress["status"] in PENDING:
                self.progress["status"] = "cancelled"
                self.device = None
                if self.candidate:
                    self.cleanup_stage(self.candidate)
                self.candidate = self.replacement = None
                if self.child and self.child.poll() is None:
                    try:
                        self.child.stdin.write("cancel\n")
                        self.child.stdin.flush()
                    except (BrokenPipeError, OSError):
                        pass
            return self.progress.copy()

    def disconnect(self):
        with self.lock:
            if self.progress and self.progress["status"] in PENDING:
                raise ValueError("provider_connection_busy")
            if not self.fixture:
                (self.profile / "auth.json").unlink(missing_ok=True)
            self.generation += 1
            self.identity = None
            self.fingerprint = None
            self.save_metadata()
