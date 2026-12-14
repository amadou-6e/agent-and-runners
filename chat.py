"""Serve a shared local chat for registered agent backends."""

import argparse
from collections.abc import Callable
from functools import partial
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
from secrets import compare_digest, token_urlsafe
from threading import Lock
from urllib.parse import parse_qs, urlsplit
from uuid import UUID

from codex_backend import run_turn


MAX_REQUEST = 64 * 1024
WEB = Path(__file__).with_name("web")
STATIC = {
    "/": ("index.html", "text/html"),
    "/chat.css": ("chat.css", "text/css"),
    "/chat.js": ("chat.js", "text/javascript"),
}
Turn = Callable[[str, str | None], tuple[str, str]]


class Conversation:
    """Keep the backend's opaque session reference out of browser requests."""

    def __init__(self, label: str, run: Turn, session_id: str | None = None):
        self.label = label
        self.run = run
        self.session_id = session_id
        self.messages: tuple[dict[str, str], ...] = ()
        self.failed = False

    def send(self, prompt: str) -> None:
        try:
            session_id, answer = self.run(prompt, self.session_id)
        except (OSError, ValueError):
            # Retain the last confirmed transcript and prevent a blind replay.
            self.failed = True
            raise
        self.session_id = session_id
        self.messages += (
            {"role": "user", "text": prompt},
            {"role": "assistant", "text": answer},
        )

    def reset(self) -> None:
        self.session_id = None
        self.messages = ()
        self.failed = False

    def snapshot(self) -> dict:
        return {"messages": self.messages, "failed": self.failed}


class ChatServer(ThreadingHTTPServer):
    """Bind the application and its request capability to a loopback port."""

    def __init__(self, port: int, backends: dict[str, Conversation]):
        super().__init__(("127.0.0.1", port), ChatHandler)
        self.host = f"127.0.0.1:{self.server_port}"
        self.origin = f"http://{self.host}"
        self.token = token_urlsafe(32)
        self.backends = backends
        self.operation = Lock()

    @property
    def url(self) -> str:
        return f"{self.origin}/#{self.token}"


class ChatHandler(BaseHTTPRequestHandler):
    server: ChatServer

    def log_message(self, format, *args):
        return

    def reply(self, status: HTTPStatus, body: bytes, content_type: str) -> None:
        self.send_response(status)
        self.send_header("Content-Type", content_type + "; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header(
            "Content-Security-Policy",
            "default-src 'none'; script-src 'self'; style-src 'self'; "
            "connect-src 'self'; form-action 'none'; frame-ancestors 'none'",
        )
        self.end_headers()
        self.wfile.write(body)

    def json_reply(self, status: HTTPStatus, data: dict) -> None:
        self.reply(status, json.dumps(data).encode(), "application/json")

    def permitted(self, require_origin: bool = False) -> bool:
        if self.headers.get("Host") != self.server.host:
            return False
        origin = self.headers.get("Origin")
        if require_origin and origin != self.server.origin:
            return False
        expected = f"Bearer {self.server.token}".encode()
        return compare_digest(self.headers.get("Authorization", "").encode(), expected)

    def do_GET(self) -> None:
        url = urlsplit(self.path)
        if self.headers.get("Host") != self.server.host:
            self.json_reply(HTTPStatus.FORBIDDEN, {"error": "Use the printed local URL."})
        elif url.path in STATIC:
            name, content_type = STATIC[url.path]
            self.reply(HTTPStatus.OK, (WEB / name).read_bytes(), content_type)
        elif not self.permitted():
            self.json_reply(HTTPStatus.FORBIDDEN, {"error": "Use the printed local URL."})
        elif url.path == "/api/backends":
            self.json_reply(HTTPStatus.OK, {
                "backends": [
                    {"id": key, "label": chat.label}
                    for key, chat in self.server.backends.items()
                ],
            })
        elif url.path == "/api/chat":
            key = parse_qs(url.query).get("backend", [""])[0]
            chat = self.server.backends.get(key)
            if chat is None:
                self.json_reply(HTTPStatus.NOT_FOUND, {"error": "Backend unavailable."})
            else:
                self.json_reply(HTTPStatus.OK, chat.snapshot())
        else:
            self.json_reply(HTTPStatus.NOT_FOUND, {"error": "Unknown route."})

    def do_POST(self) -> None:
        if not self.permitted(require_origin=True):
            self.json_reply(HTTPStatus.FORBIDDEN, {"error": "Use the printed local URL."})
            return
        if self.path not in {"/api/turn", "/api/reset"}:
            self.json_reply(HTTPStatus.NOT_FOUND, {"error": "Unknown route."})
            return
        try:
            size = int(self.headers.get("Content-Length", "0"))
            if not 0 < size <= MAX_REQUEST or self.headers.get_content_type() != "application/json":
                raise ValueError
            self.connection.settimeout(10)
            request = json.loads(self.rfile.read(size))
            key = request["backend"]
            if not isinstance(key, str):
                raise ValueError
            if self.path == "/api/turn":
                prompt = request["prompt"]
                if not isinstance(prompt, str) or not prompt.strip():
                    raise ValueError
        except (KeyError, OSError, TypeError, ValueError):
            self.json_reply(HTTPStatus.BAD_REQUEST, {"error": "Invalid chat request."})
            return
        chat = self.server.backends.get(key)
        if chat is None:
            self.json_reply(HTTPStatus.NOT_FOUND, {"error": "Backend unavailable."})
            return
        if not self.server.operation.acquire(blocking=False):
            self.json_reply(HTTPStatus.CONFLICT, {"error": "A turn is already running."})
            return
        try:
            self.apply(chat, prompt if self.path == "/api/turn" else None)
        finally:
            self.server.operation.release()

    def apply(self, chat: Conversation, prompt: str | None) -> None:
        if prompt is None:
            chat.reset()
        elif chat.failed:
            self.json_reply(HTTPStatus.CONFLICT, {
                "error": "The last turn was unconfirmed. Check the provider history or start a new chat.",
            })
            return
        else:
            try:
                chat.send(prompt)
            except (OSError, ValueError):
                self.json_reply(HTTPStatus.BAD_GATEWAY, {
                    "error": "The backend did not confirm the turn. Check its login and history, then start a new chat.",
                })
                return
        self.json_reply(HTTPStatus.OK, chat.snapshot())


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workspace", type=Path, default=Path.cwd())
    parser.add_argument("--port", type=int, default=0)
    parser.add_argument("--resume", type=UUID, metavar="CODEX_THREAD_ID")
    args = parser.parse_args()
    if not args.workspace.is_dir():
        parser.error("--workspace must be an existing directory")
    if not 0 <= args.port <= 65535:
        parser.error("--port must be between 0 and 65535")
    codex = Conversation(
        "Codex · Local",
        partial(run_turn, workspace=args.workspace),
        str(args.resume) if args.resume else None,
    )
    with ChatServer(args.port, {"codex-local": codex}) as server:
        print(f"Open {server.url} in your browser.", flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass


if __name__ == "__main__":
    main()
