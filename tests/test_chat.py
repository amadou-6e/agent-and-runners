from http.client import HTTPConnection
import json
from threading import Thread
import unittest

from chat import ChatServer, Conversation


class ChatServerTests(unittest.TestCase):
    def setUp(self):
        self.calls = []
        self.server = ChatServer(0, {
            "local": Conversation("Local backend", self.turn("native")),
            "docker": Conversation("Docker backend", self.turn("container")),
        })
        self.worker = Thread(target=self.server.serve_forever)
        self.worker.start()
        self.addCleanup(self.server.server_close)
        self.addCleanup(self.worker.join)
        self.addCleanup(self.server.shutdown)

    def turn(self, name):
        def run(prompt, session_id):
            self.calls.append((name, prompt, session_id))
            if prompt == "Fail":
                raise ValueError("private provider error")
            return f"{name}-session", f"{name}: {prompt}"
        return run

    def request(self, method, path, body=None, *, auth=True, origin=None):
        connection = HTTPConnection(self.server.host, timeout=3)
        headers = {}
        if auth:
            headers["Authorization"] = "Bearer " + self.server.token
        if method == "POST":
            headers["Origin"] = origin or self.server.origin
            headers["Content-Type"] = "application/json"
        try:
            connection.request(method, path, json.dumps(body) if body is not None else None, headers)
            response = connection.getresponse()
            return response.status, json.loads(response.read())
        finally:
            connection.close()

    def test_same_api_routes_two_backends_and_preserves_exact_session(self):
        code, catalog = self.request("GET", "/api/backends")
        self.assertEqual(code, 200)
        self.assertEqual([item["id"] for item in catalog["backends"]], ["local", "docker"])
        for backend, prompt in [("local", "First"), ("docker", "Other"), ("local", "Follow up")]:
            code, state = self.request("POST", "/api/turn", {"backend": backend, "prompt": prompt})
            self.assertEqual(code, 200)
            self.assertNotIn("session_id", state)
        self.assertEqual(self.calls, [
            ("native", "First", None), ("container", "Other", None),
            ("native", "Follow up", "native-session"),
        ])
        self.assertEqual([item["text"] for item in state["messages"]][::2], ["First", "Follow up"])
        code, other = self.request("GET", "/api/chat?backend=docker")
        self.assertEqual((code, other["messages"][0]["text"]), (200, "Other"))
        code, reset = self.request("POST", "/api/reset", {"backend": "local"})
        self.assertEqual((code, reset["messages"]), (200, []))

    def test_requires_local_origin_and_capability_before_dispatch(self):
        payload = {"backend": "local", "prompt": "Do not dispatch"}
        self.assertEqual(self.request("GET", "/api/backends", auth=False)[0], 403)
        self.assertEqual(self.request("POST", "/api/turn", payload, auth=False)[0], 403)
        self.assertEqual(self.request("POST", "/api/turn", payload, origin="https://example.com")[0], 403)
        self.assertEqual(self.calls, [])

    def test_unconfirmed_turn_fences_followups_without_leaking_provider_errors(self):
        payload = {"backend": "local", "prompt": "Fail"}
        code, error = self.request("POST", "/api/turn", payload)
        self.assertEqual(code, 502)
        self.assertNotIn("private provider error", error["error"])
        self.assertEqual(self.request("POST", "/api/turn", payload)[0], 409)
        self.assertEqual(len(self.calls), 1)
