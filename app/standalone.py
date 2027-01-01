"""Serve the extracted Laomedo chat with standalone local adapters."""

import argparse
from copy import deepcopy
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import mimetypes
from pathlib import Path
import secrets
from shutil import which
import subprocess
import sys
from tempfile import TemporaryDirectory
from threading import RLock, Thread
import time
from urllib.parse import parse_qsl, urlsplit
from uuid import UUID, uuid4

from local_provider import ProviderAccount, PENDING, new_env
from codex_backend import completed_turn
from docker_runner import ResumeRejected, RunnerRefused

ROOT = Path(__file__).parent
DIST = ROOT / "dist"
STATUS_ERROR_SECONDS = 30
CODEX_RESTART_REFUSAL = "resume_after_runner_restart_forbidden"

NATIVE_FLAGS = [
    "-a",
    "never",
    "--disable",
    "shell_tool",
    "--disable",
    "unified_exec",
    "--disable",
    "apps",
    "--disable",
    "hooks",
    "--disable",
    "plugins",
    "-c",
    'web_search="disabled"',
    "-c",
    'default_permissions="standalone_chat"',
]


def native_flags(executable, state):
    # Allow the Codex sandbox helper and the platform's minimal runtime mounts.
    # The profile and conversation storage remain outside these mounts.
    filesystem = (
        '{":minimal"="read",'
        + json.dumps(executable)
        + '="read",'
        + json.dumps(str(state.resolve()))
        + '="deny"}'
    )
    return [*NATIVE_FLAGS, "-c", "permissions.standalone_chat.filesystem=" + filesystem]


def native_binary(workspace):
    """Require a successful no-account filesystem probe before enabling native chat."""
    executable = which("codex")
    if sys.platform != "linux" or not executable or not which("node"):
        return None
    executable = str(Path(executable).resolve())
    try:
        with TemporaryDirectory(prefix="agent-and-runners-probe-") as profile:
            canary = Path(profile) / "canary"
            canary.write_text("synthetic filesystem probe\n", encoding="utf-8")
            opts = {
                "cwd": workspace,
                "env": new_env(Path(profile)),
                "capture_output": True,
                "timeout": 12,
            }
            version = subprocess.run(
                [executable, "--version"], **opts, check=True
            ).stdout.strip()
            if version != b"codex-cli 0.177.4":
                return None
            probe = subprocess.run(
                [
                    executable,
                    *native_flags(executable, Path(profile)),
                    "sandbox",
                    "--",
                    "/bin/sh",
                    "-c",
                    'if IFS= read -r sample 2>/dev/null < "$1"; then exit 42; fi; printf denied',
                    "sh",
                    str(canary),
                ],
                **opts,
                check=True,
            )
            if probe.stdout != b"denied":
                return None
    except (OSError, subprocess.SubprocessError):
        return None
    return executable


class Chat:
    def __init__(self, state, account, workspace, docker=None, hybrid=None):
        """Restore app conversations and select exactly one explicitly enabled backend."""
        self.lock = RLock()
        self.statefile = state / "conversations.json"
        self.account = account
        self.docker = docker
        self.hybrid = hybrid
        self.workspace = workspace
        self.native_executable = (
            None if docker or hybrid or account.fixture else native_binary(workspace)
        )
        self.native_available = bool(
            docker or hybrid or account.fixture or self.native_executable
        )
        if not hybrid:
            account.configure(self.native_executable)
        self.rows = (
            json.loads(self.statefile.read_text(encoding="utf-8"))
            if self.statefile.is_file()
            else {}
        )
        self.children = {}
        self.catalog = []
        self.docker_catalogs = {}
        recovering = []
        for row in self.rows.values():
            conversation = row["conversation"]
            active = conversation["active_message_id"]
            if active:
                message = next(
                    (item for item in row["messages"] if item["id"] == active), None
                )
                if self.docker and message is not None:
                    recovering.append((conversation, message))
                    continue
                conversation.update(active_message_id=None, state="attention")
                if message is not None:
                    message.update(
                        state="unknown", error_code="assistant_dispatch_unknown"
                    )
            elif (
                self.docker
                and conversation["provider"] == "codex"
                and conversation["state"] == "idle"
                and conversation.get("thread_id")
                and row["messages"]
                and row["messages"][-1].get("error_code") == CODEX_RESTART_REFUSAL
            ):
                conversation.update(state="attention", error_code=CODEX_RESTART_REFUSAL)
        self.save()
        for conversation, message in recovering:
            Thread(
                target=self.run_docker,
                args=(conversation, message),
                kwargs={"recover": True},
                daemon=True,
            ).start()

    def save(self):
        temporary = self.statefile.with_suffix(".tmp")
        temporary.write_text(json.dumps(self.rows), encoding="utf-8")
        temporary.replace(self.statefile)

    def connections(self):
        """Return public account bindings from the selected backend only."""
        if self.hybrid:
            return self.hybrid.connections()
        return (self.docker or self.account).connections()

    def connection(self, data):
        for row in self.connections():
            if row["connection_id"] == data.get("connection_id") and row[
                "provider"
            ] == data.get("provider"):
                # The OpenCode controller verifies custody of a locally saved Go key.
                unverified_go_key = (
                    self.docker is not None
                    and row["provider"] == "opencode"
                    and row.get("method") == "opencode_go_key"
                    and row["auth_state"] == "unavailable"
                )
                if row["lifecycle"] != "connected" or (
                    row["auth_state"] != "ready" and not unverified_go_key
                ):
                    break
                if row["generation"] != data.get("connection_generation"):
                    raise ValueError("provider_connection_changed")
                return row
        raise ValueError("provider_connection_unavailable")

    def create(self, data):
        connection = self.connection(data)
        key = str(uuid4())
        linked = data.get("linked_conversation_id")
        if linked is not None and (
            not isinstance(linked, str) or linked not in self.rows
        ):
            raise ValueError("assistant_conversation_not_found")
        self.rows[key] = {
            "conversation": {
                "id": key,
                "title": "New chat",
                "provider": connection["provider"],
                "state": "idle",
                "model": data.get("model"),
                "effort": data.get("effort"),
                "connection_id": connection["connection_id"],
                "connection_generation": connection["generation"],
                "active_message_id": None,
                "error_code": None,
                "run_id": None if self.docker else key,
                "thread_id": None,
                "updated_at": time.time(),
                "linked_conversation_id": linked,
            },
            "messages": [],
            "drafts": [],
            "next_cursor": None,
        }
        self.save()
        return {"id": key}

    def send(self, key, body, *, native_command=None):
        row = self.rows[key]
        conversation = row["conversation"]
        request = str(UUID(body["client_message_id"]))
        text, model, effort = body.get("text"), body.get("model"), body.get("effort")
        initial = body.get("initial_native_command")
        existing = next(
            (
                message
                for message in row["messages"]
                if message["client_message_id"] == request
            ),
            None,
        )
        if existing:
            if any(
                existing.get(name) != value
                for name, value in (
                    ("text", text),
                    ("model", model),
                    ("effort", effort),
                    ("initial_native_command", initial),
                    ("native_command", native_command),
                )
            ):
                raise ValueError("assistant_dispatch_unknown")
            return existing.copy()
        if any(
            entry["conversation"]["active_message_id"] for entry in self.rows.values()
        ) or (self.account.progress and self.account.progress["status"] in PENDING):
            raise ValueError("provider_connection_busy")
        connection = self.connection(conversation)
        if conversation["state"] == "attention":
            raise ValueError(
                conversation.get("error_code") or "assistant_dispatch_unknown"
            )
        if not self.native_available:
            raise ValueError("provider_connection_unavailable")
        if not isinstance(text, str) or not text.strip() or len(text) > 12000:
            raise ValueError("assistant_connection_unavailable")
        initial_status = (
            self.docker
            and initial == "status"
            and text == "/status"
            and conversation["provider"] == "codex"
            and not conversation["run_id"]
        )
        if (initial and not initial_status) or (
            text.lstrip().startswith("/") and not (native_command or initial_status)
        ):
            raise ValueError("native_command_not_supported")
        catalog = (
            self.hybrid.catalog(conversation)
            if self.hybrid
            else (
                self.docker_catalogs.get(
                    (connection["connection_id"], connection["generation"]), []
                )
                if self.docker
                else self.catalog
            )
        )
        if not any(
            item["id"] == model and effort in item["efforts"] for item in catalog
        ):
            raise ValueError("provider_connection_unavailable")
        message = {
            "id": str(uuid4()),
            "attempt_id": str(uuid4()),
            "client_message_id": request,
            "text": text,
            "model": model,
            "effort": effort,
            "state": "running",
            "response": None,
            "error_code": None,
            "created_at": time.time(),
            "run_id": conversation["run_id"],
            "stop_requested": False,
        }
        if initial_status:
            message["initial_native_command"] = "status"
        if native_command:
            message.update(native_command=native_command, native_action_id=request)
        row["messages"].append(message)
        conversation.update(
            active_message_id=message["id"], state="running", model=model, effort=effort
        )
        if conversation["title"] == "New chat":
            conversation["title"] = " ".join(text.split())[:70]
        self.save()
        target = self.run_docker if self.docker else self.run
        Thread(target=target, args=(conversation, message), daemon=True).start()
        return message.copy()

    def run_docker(self, conversation, message, *, recover=False):
        error = "assistant_dispatch_unknown"
        try:
            with self.lock:
                if not recover and message["stop_requested"]:
                    message["state"] = "cancelled"
                    conversation["state"] = "idle"
                    return
            run, attempt = self.docker_identity(conversation, message, recover=recover)
            with self.lock:
                message.update(run_id=run, runner_attempt=attempt)
                self.save()
            cancel_sent = False
            last_seen = time.monotonic()
            last_active = last_seen
            while True:
                try:
                    record = self.docker.status(conversation, run)
                    observed = record.get("activity_attempt_id") or record.get(
                        "activity_initial_attempt_id"
                    )
                    finished = (
                        observed == attempt
                        and record.get("attempt_finished") is True
                        and self.docker.settled(conversation, run)
                    )
                    terminal = record.get("status") in {
                        "completed",
                        "cancelled",
                        "failed",
                        "interrupted",
                        "unknown",
                    }
                    if terminal and conversation["thread_id"] and observed != attempt:
                        receipt = self.docker.resume_receipt(conversation, run, attempt)
                        if receipt.get("status") == "unknown":
                            break
                    if not terminal and observed == attempt:
                        last_active = time.monotonic()
                    elif not finished and time.monotonic() - last_active >= 180:
                        break
                    last_seen = time.monotonic()
                except ResumeRejected:
                    raise
                except (ValueError, OSError, self.docker.failure):
                    if time.monotonic() - last_seen >= STATUS_ERROR_SECONDS:
                        break
                    time.sleep(0.5)
                    continue
                if finished:
                    status = record["status"]
                    with self.lock:
                        if (
                            status == "cancelled"
                            and record.get("cancel_confirmed") is True
                        ):
                            can_resume = conversation["thread_id"] is None or (
                                record.get("thread_id") == conversation["thread_id"]
                                and record.get("post_run_hash")
                                == conversation.get("workspace_hash")
                            )
                            message["state"] = "cancelled"
                            conversation["state"] = (
                                "idle" if can_resume else "attention"
                            )
                            return
                        checkpoint = all(
                            isinstance(record.get(field), str) and record[field]
                            for field in ("thread_id", "post_run_hash")
                        )
                        answer = record.get("answer")
                        compacted = (
                            message.get("native_command", {}).get("name") == "compact"
                        )
                        if (
                            status == "completed"
                            and checkpoint
                            and (isinstance(answer, str) and answer or compacted)
                        ):
                            if conversation["thread_id"] not in (
                                None,
                                record["thread_id"],
                            ):
                                break
                            conversation.update(
                                run_id=run,
                                thread_id=record["thread_id"],
                                workspace_hash=record["post_run_hash"],
                                state="idle",
                            )
                            message.update(
                                state="completed",
                                response=answer if isinstance(answer, str) else None,
                            )
                            return
                    error = record.get("error_category") or error
                    break
                if (
                    message["stop_requested"]
                    and observed == attempt
                    and record.get("status") in {"prepared", "running"}
                    and not cancel_sent
                ):
                    cancel_sent = True
                    try:
                        self.docker.cancel(conversation, run)
                    except (ValueError, OSError, self.docker.failure):
                        # The cancellation response may have been lost. Observe the same attempt.
                        pass
                time.sleep(0.25)
        except RunnerRefused as refusal:
            with self.lock:
                code = str(refusal)
                message.update(state="failed", error_code=code)
                if (
                    code == CODEX_RESTART_REFUSAL
                    and conversation["provider"] == "codex"
                    and conversation.get("thread_id")
                ):
                    conversation.update(state="attention", error_code=code)
                else:
                    conversation.update(state="idle")
        except (ValueError, KeyError, TypeError, OSError, self.docker.failure):
            pass
        finally:
            with self.lock:
                if message["state"] == "running":
                    message.update(
                        state="unknown",
                        error_code=(
                            error
                            if isinstance(error, str) and error.isidentifier()
                            else "assistant_dispatch_unknown"
                        ),
                    )
                    conversation.update(state="attention")
                conversation.update(active_message_id=None, updated_at=time.time())
                self.save()

    def docker_identity(self, conversation, message, *, recover):
        if recover and message.get("runner_attempt") and message.get("run_id"):
            return message["run_id"], message["runner_attempt"]
        if not recover:
            try:
                return self.docker.start(conversation, message)
            except RunnerRefused:
                raise
            except (ValueError, KeyError, TypeError, OSError, self.docker.failure):
                pass
        for wait in (0, 0.25, 0.5, 1, 2):
            time.sleep(wait)
            try:
                return self.docker.lookup(conversation, message)
            except ResumeRejected:
                raise
            except (ValueError, KeyError, TypeError, OSError, self.docker.failure):
                continue
        raise ValueError("assistant_dispatch_unknown")

    def docker_command(self, method, key, body):
        from laomedo.agents.agents.base.models import NativeCommandInvocation

        with self.lock:
            row = self.rows[key]
            conversation = row["conversation"].copy()
        if method == "GET":
            return self.docker.commands(conversation)
        if method != "POST":
            raise ValueError("provider_request_refused")
        request = str(UUID(body["operation_key"]))
        invocation = NativeCommandInvocation.model_validate(
            {field: body[field] for field in ("name", "arguments", "catalog_revision")}
        )
        command = invocation.model_dump(mode="json")
        with self.lock:
            previous = next(
                (
                    message
                    for message in row["messages"]
                    if message.get("native_action_id") == request
                ),
                None,
            )
            if previous:
                if previous.get("native_command") != command:
                    raise ValueError("assistant_action_conflict")
                return previous.copy()
        catalog = self.docker.commands(conversation)
        selection = next(
            (
                item
                for item in catalog["commands"]
                if item["name"] == invocation.name and item["executable"]
            ),
            None,
        )
        if catalog.get("revision") != invocation.catalog_revision or not selection:
            raise ValueError("native_command_catalog_changed")
        if invocation.arguments and not selection["accepts_arguments"]:
            raise ValueError("native_command_arguments_invalid")
        with self.lock:
            current = self.rows[key]["conversation"]
            if current != conversation:
                raise ValueError("native_command_catalog_changed")
            return self.send(
                key,
                {
                    "client_message_id": request,
                    "text": invocation.text(),
                    "model": conversation["model"],
                    "effort": conversation["effort"],
                },
                native_command=command,
            )

    def run(self, conversation, message):
        if self.hybrid:
            return self.run_hybrid(conversation, message)
        thread = conversation["thread_id"]
        key = conversation["id"]
        try:
            if self.account.fixture:
                time.sleep(0.35)
                answer = "This is a fixture reply for the extracted chat."
                thread = thread or str(uuid4())
            else:
                command = [
                    self.native_executable,
                    *native_flags(self.native_executable, self.account.state),
                    "exec",
                    "--ignore-user-config",
                    "--cd",
                    str(self.workspace),
                    "--skip-git-repo-check",
                    "--json",
                    "-c",
                    'cli_auth_credentials_store="file"',
                    "-c",
                    'forced_login_method="chatgpt"',
                    "-c",
                    'model_provider="openai"',
                    "-m",
                    message["model"],
                    "-c",
                    "model_reasoning_effort=" + json.dumps(message["effort"]),
                ]
                if thread:
                    command.extend(["resume", thread])
                with self.lock:
                    if message["stop_requested"]:
                        raise RuntimeError
                    child = subprocess.Popen(
                        [*command, "-"],
                        stdin=subprocess.PIPE,
                        stdout=subprocess.PIPE,
                        stderr=subprocess.DEVNULL,
                        encoding="utf-8",
                        cwd=self.workspace,
                        env=new_env(self.account.profile),
                    )
                    self.children[key] = child
                stdout, _ = child.communicate(message["text"])
                if child.returncode:
                    raise ValueError("Could not verify the turn.")
                receipt, answer = completed_turn(
                    stdout, UUID(thread) if thread else None
                )
                thread = str(receipt)
            with self.lock:
                if message["stop_requested"]:
                    raise RuntimeError
                conversation.update(thread_id=thread, state="idle")
                message.update(state="completed", response=answer)
        except RuntimeError:
            with self.lock:
                conversation["state"] = "attention"
                message.update(state="unknown", error_code="assistant_dispatch_unknown")
        except (OSError, ValueError):
            with self.lock:
                conversation["state"] = "attention"
                message.update(state="unknown", error_code="assistant_dispatch_unknown")
        finally:
            with self.lock:
                self.children.pop(key, None)
                conversation.update(active_message_id=None, updated_at=time.time())
                self.save()

    def run_hybrid(self, conversation, message):
        """Use real external-profile chat while retaining app history and stop handling."""
        key = conversation["id"]

        def register(child):
            """Make the owned process visible to Stop before accepting its response."""
            with self.lock:
                self.children[key] = child
                if message["stop_requested"] and child.poll() is None:
                    child.terminate()

        try:
            with self.lock:
                history = [
                    {"user": item["text"], "assistant": item["response"]}
                    for item in self.rows[key]["messages"]
                    if item["state"] == "completed"
                ]
            answer = self.hybrid.run(conversation, message, history, register)
            with self.lock:
                if message["stop_requested"]:
                    message.update(state="cancelled")
                else:
                    message.update(state="completed", response=answer)
                conversation["state"] = "idle"
        except (ValueError, OSError, subprocess.SubprocessError) as error:
            with self.lock:
                code = str(error)
                message.update(
                    state="cancelled" if message["stop_requested"] else "failed",
                    error_code=(
                        None
                        if message["stop_requested"]
                        else (
                            code
                            if code.isidentifier()
                            else "hybrid_native_request_failed"
                        )
                    ),
                )
                conversation["state"] = "idle"
        finally:
            with self.lock:
                self.children.pop(key, None)
                conversation.update(active_message_id=None, updated_at=time.time())
                self.save()

    def routes(self, method, parts, data, query=None):
        """Validate assistant requests against the selected backend and bound account."""
        query = query or {}
        if self.hybrid and parts == ["models"] and method == "GET":
            binding = dict(
                query, connection_generation=int(query["connection_generation"])
            )
            self.connection(binding)
            return {
                "provider": binding["provider"],
                "models": self.hybrid.catalog(binding),
            }
        if (
            self.docker
            and len(parts) == 3
            and parts[0] == "conversations"
            and parts[2] == "native-commands"
        ):
            return self.docker_command(method, parts[1], data)
        if self.docker and parts == ["models"] and method == "GET":
            binding = dict(
                query, connection_generation=int(query["connection_generation"])
            )
            row = self.connection(binding)
            models = self.docker.catalog(binding)
            with self.lock:
                self.docker_catalogs[(row["connection_id"], row["generation"])] = models
            return {"provider": row["provider"], "models": models}
        if (
            self.docker
            and len(parts) == 3
            and parts[0] == "conversations"
            and parts[2] == "activity"
            and method == "GET"
        ):
            with self.lock:
                row = self.rows[parts[1]]
                message = next(
                    (
                        item.copy()
                        for item in row["messages"]
                        if item["attempt_id"] == query.get("attempt")
                    ),
                    {},
                )
                conversation = row["conversation"].copy()
            if message.get("runner_attempt") and message.get("run_id"):
                return self.docker.activity(
                    conversation,
                    message["run_id"],
                    message["runner_attempt"],
                    int(query.get("after", 0)),
                )
        with self.lock:
            if parts == ["status"]:
                return {"available": True}
            if parts == ["connections"]:
                return {"connections": self.connections()}
            if parts == ["models"]:
                if not any(
                    item["auth_state"] == "ready" for item in self.account.connections()
                ):
                    raise ValueError("provider_connection_unavailable")
                self.catalog = self.account.catalog()
                return {"provider": "codex", "models": self.catalog}
            if parts[-1:] == ["native-commands"]:
                return {"state": "unavailable", "commands": []}
            if parts == ["conversations"]:
                if method == "POST":
                    return self.create(data)
                return {
                    "conversations": sorted(
                        (row["conversation"].copy() for row in self.rows.values()),
                        key=lambda row: row["updated_at"],
                        reverse=True,
                    ),
                    "next_cursor": None,
                }
            if parts[:1] == ["conversations"] and len(parts) >= 2:
                key = parts[1]
                if key not in self.rows:
                    raise ValueError("assistant_conversation_not_found")
                row = self.rows[key]
                chat = row["conversation"]
                action = parts[2:]
                if method == "GET" and not action:
                    return deepcopy(row)
                if method == "GET" and action == ["activity"]:
                    return {
                        "available": False,
                        "reason": "activity_unavailable",
                        "projection": None,
                        "closed": True,
                        "complete": None,
                    }
                if method == "POST" and action == ["messages"]:
                    return self.send(key, data)
                if method == "POST" and action == ["stop"]:
                    message = next(
                        (
                            item
                            for item in row["messages"]
                            if item["id"] == chat["active_message_id"]
                        ),
                        None,
                    )
                    if not message or message["attempt_id"] != data.get("attempt_id"):
                        raise ValueError("assistant_dispatch_unknown")
                    message["stop_requested"] = True
                    chat["state"] = "stopping"
                    child = self.children.get(key)
                    if child and child.poll() is None:
                        child.terminate()
                    self.save()
                    return {}
                if method == "PATCH" and not action:
                    title = data.get("title", "")
                    if not isinstance(title, str) or not 1 <= len(title.strip()) <= 80:
                        raise ValueError("assistant_connection_unavailable")
                    chat.update(title=title.strip(), updated_at=time.time())
                    self.save()
                    return chat.copy()
                if method == "DELETE" and not action and not chat["active_message_id"]:
                    del self.rows[key]
                    self.save()
                    return {"deleted": True}
            raise ValueError("assistant_connection_unavailable")


class StandaloneServer(ThreadingHTTPServer):
    def __init__(self, state, fixture, port, *, docker=False, hybrid_settings=None):
        """Open a capability-protected loopback app with an explicit execution mode."""
        super().__init__(("127.0.0.1", port), Handler)
        self.host = f"127.0.0.1:{self.server_port}"
        self.origin = f"http://{self.host}"
        self.token = secrets.token_urlsafe(32)
        self.fixture = fixture
        self.docker = None
        self.hybrid = None
        self.account = ProviderAccount(state, fixture)
        self.working = TemporaryDirectory(prefix="agent-and-runners-workspace-")
        try:
            if hybrid_settings is not None:
                if fixture or docker:
                    raise ValueError("hybrid_mode_conflict")
                from hybrid.service import HybridLogin

                self.hybrid = HybridLogin(state, hybrid_settings)
            if docker:
                from docker_runner import DockerRunner

                self.docker = DockerRunner(state, self.token)
            self.chat = Chat(
                state, self.account, Path(self.working.name), self.docker, self.hybrid
            )
        except Exception:
            self.server_close()
            raise

    def server_close(self):
        super().server_close()
        try:
            if self.docker:
                self.docker.close()
            if self.hybrid:
                self.hybrid.close()
        finally:
            self.working.cleanup()

    def providers(self, method, parts, data, query=None):
        """Route production provider operations, refusing native OAuth actions in hybrid mode."""
        if self.hybrid:
            if method == "GET" and not parts:
                return {"connections": self.hybrid.connections()}
            raise ValueError("hybrid_use_simulated_login")
        if self.docker:
            return self.docker.providers(method, parts, data, query or {})
        account = self.account
        if not parts and method == "GET":
            return {"connections": account.connections()}
        if parts == ["attempts"] and method == "POST":
            with self.chat.lock:
                if not self.chat.native_available:
                    raise ValueError("provider_connection_unavailable")
                if any(
                    row["conversation"]["active_message_id"]
                    for row in self.chat.rows.values()
                ):
                    raise ValueError("provider_connection_busy")
                return account.begin(data.get("provider"))
        if parts[:1] == ["attempts"] and len(parts) >= 2:
            if method == "GET" and len(parts) == 2:
                return account.attempt(parts[1])["progress"]
            if method == "POST" and parts[2:] == ["cancel"]:
                return account.cancel(parts[1])
        if parts[:2] == ["codex", "attempts"] and len(parts) >= 3:
            if method == "GET" and len(parts) == 3:
                return account.attempt(parts[2])
            if method == "POST" and parts[3:] == ["confirm"]:
                with self.chat.lock:
                    if any(
                        row["conversation"]["active_message_id"]
                        for row in self.chat.rows.values()
                    ):
                        raise ValueError("provider_connection_busy")
                    return account.confirm(parts[2])
        if parts == [account.connection_id, "disconnect"]:
            with self.chat.lock:
                active = sum(
                    bool(row["conversation"]["active_message_id"])
                    for row in self.chat.rows.values()
                )
                if method == "GET":
                    return {
                        "connection_id": account.connection_id,
                        "generation": account.generation,
                        "active_runs": active,
                        "revision": account.generation,
                    }
                if active or data.get("generation") != account.generation:
                    raise ValueError("provider_connection_busy")
                account.disconnect()
                return {"connection_id": account.connection_id, "status": "removed"}
        raise ValueError("provider_connection_unavailable")

    def hybrid_routes(self, method, parts, data):
        """Expose alias-only test routes behind the same local capability and Origin checks."""
        if not self.hybrid:
            raise ValueError("hybrid_mode_disabled")
        if method == "GET" and parts == ["profiles"]:
            return {
                "profiles": self.hybrid.profiles(),
                "connections": self.hybrid.connections(),
            }
        with self.chat.lock:
            if any(
                row["conversation"]["active_message_id"]
                for row in self.chat.rows.values()
            ):
                raise ValueError("provider_connection_busy")
            if method == "POST" and parts == ["connect"]:
                return self.hybrid.connect(data)
            if (
                method == "POST"
                and parts == ["disconnect"]
                and set(data) == {"connection_id"}
            ):
                return self.hybrid.disconnect(str(UUID(data["connection_id"])))
        raise ValueError("hybrid_request_refused")


class Handler(BaseHTTPRequestHandler):
    server: StandaloneServer

    def log_message(self, format, *args):
        pass

    def reply(self, body, content_type, status=200):
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header(
            "Content-Security-Policy",
            "default-src 'none'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; font-src 'self'; connect-src 'self'; frame-ancestors 'none'; form-action 'none'",
        )
        self.end_headers()
        try:
            self.wfile.write(body)
        except (BrokenPipeError, ConnectionResetError):
            pass

    def fail(self, code, status=400):
        self.reply(
            json.dumps({"detail": {"code": code}}).encode(), "application/json", status
        )

    def handle_route(self):
        if self.headers.get("Host") != self.server.host:
            return self.fail("provider_session_required", 403)
        parsed = urlsplit(self.path)
        path = parsed.path
        if path in {
            "/",
            "/assistant",
            "/settings/providers",
            "/login",
        } or path.startswith("/assets/"):
            if self.command != "GET":
                return self.fail("provider_request_refused", 405)
            file = (
                DIST / (path[1:] if path.startswith("/assets/") else "index.html")
            ).resolve()
            if not file.is_relative_to(DIST.resolve()) or not file.is_file():
                return self.fail("provider_connection_unavailable", 404)
            content_type = (
                "text/javascript"
                if file.suffix == ".js"
                else mimetypes.guess_type(file)[0]
            )
            return self.reply(
                file.read_bytes(), content_type or "application/octet-stream"
            )
        if not secrets.compare_digest(
            self.headers.get("Authorization", "").encode(),
            ("Bearer " + self.server.token).encode(),
        ) or (
            self.command != "GET" and self.headers.get("Origin") != self.server.origin
        ):
            return self.fail("provider_session_required", 403)
        try:
            data = {}
            if self.command in {"POST", "PATCH"}:
                length = int(self.headers.get("Content-Length", "0"))
                if (
                    not 0 < length <= 64000
                    or self.headers.get_content_type() != "application/json"
                ):
                    return self.fail("provider_request_refused")
                self.connection.settimeout(10)
                data = json.loads(self.rfile.read(length))
                if not isinstance(data, dict):
                    return self.fail("provider_request_refused")
            parts = path.strip("/").split("/")
            query = dict(parse_qsl(parsed.query, max_num_fields=12))
            if parts == ["api", "session"] and self.command == "GET":
                from docker_runner import PROVIDERS

                result = {
                    "id": "local-owner",
                    "fixture": self.server.fixture,
                    "hybrid": self.server.hybrid is not None,
                    "providers": (
                        sorted(
                            {
                                profile.provider
                                for profile in self.server.hybrid.settings.profiles
                            }
                        )
                        if self.server.hybrid
                        else list(PROVIDERS if self.server.docker else ("codex",))
                    ),
                    "native_available": self.server.chat.native_available,
                }
            elif parts[:2] == ["api", "hybrid"]:
                if self.server.hybrid is None:
                    return self.fail("hybrid_mode_disabled", 404)
                result = self.server.hybrid_routes(self.command, parts[2:], data)
            elif parts[:2] == ["api", "providers"]:
                result = self.server.providers(self.command, parts[2:], data, query)
            elif parts[:2] == ["api", "assistant"]:
                result = self.server.chat.routes(self.command, parts[2:], data, query)
            else:
                return self.fail("provider_connection_unavailable", 404)
        except ValueError as error:
            code = str(error)
            return self.fail(
                code if code.isidentifier() else "provider_request_refused"
            )
        except (KeyError, TypeError, OSError, subprocess.SubprocessError):
            return self.fail("provider_connection_unavailable", 503)
        return self.reply(json.dumps(result).encode(), "application/json")

    do_GET = do_POST = do_DELETE = do_PATCH = handle_route


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode_flags = parser.add_mutually_exclusive_group()
    mode_flags.add_argument("--fixture", action="store_true")
    mode_flags.add_argument("--docker", action="store_true")
    mode_flags.add_argument(
        "--hybrid-login-config",
        type=Path,
        help="TEST ONLY: simulate login and use approved external native profiles for real chat.",
    )
    parser.add_argument("--state", type=Path, required=True)
    parser.add_argument("--port", type=int, default=0)
    args = parser.parse_args()
    if not (DIST / "index.html").is_file():
        parser.error("Build the standalone UI before launching.")
    if not args.state.parent.is_dir():
        parser.error("State parent must already exist.")
    args.state.mkdir(mode=0o700, exist_ok=True)
    hybrid_settings = None
    if args.hybrid_login_config:
        from hybrid.settings import HybridSettings

        try:
            hybrid_settings = HybridSettings.model_validate_json(
                args.hybrid_login_config.read_bytes()
            )
        except (ValueError, OSError):
            parser.error(
                "Invalid hybrid configuration. Use the documented absolute native paths and profile aliases."
            )
    mode = (
        "hybrid"
        if hybrid_settings
        else "docker" if args.docker else "fixture" if args.fixture else "native"
    )
    marker = args.state / "mode"
    if marker.is_file() and marker.read_text(encoding="utf-8") != mode:
        parser.error("Use separate state directories for each execution mode.")
    if not marker.exists() and args.fixture and any(args.state.iterdir()):
        parser.error("Fixture mode needs an empty state directory on first launch.")
    marker.write_text(mode, encoding="utf-8")
    with StandaloneServer(
        args.state.resolve(),
        args.fixture,
        args.port,
        docker=args.docker,
        hybrid_settings=hybrid_settings,
    ) as server:
        print(f"{server.origin}/#{server.token}", flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            if server.account.progress and server.account.progress["status"] in PENDING:
                server.account.cancel(server.account.progress["attempt_id"])
            for child in list(server.chat.children.values()):
                if child.poll() is None:
                    child.terminate()


if __name__ == "__main__":
    main()
