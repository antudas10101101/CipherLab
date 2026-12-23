"""Exercise the real loopback server without extra test dependencies."""

import http.client
import json
import socket
import threading
import time
import unittest

import uvicorn

from cipherlab import crypto
from cipherlab.server import app


class LocalServer(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.sock = socket.socket()
        cls.sock.bind(("127.0.0.1", 0))
        cls.port = cls.sock.getsockname()[1]
        cls.server = uvicorn.Server(uvicorn.Config(app, log_level="error", proxy_headers=False))
        cls.thread = threading.Thread(
            target=cls.server.run, kwargs={"sockets": [cls.sock]}, daemon=True
        )
        cls.thread.start()
        for _ in range(200):
            if cls.server.started:
                return
            time.sleep(0.025)
        raise TimeoutError("Test server did not start")

    @classmethod
    def tearDownClass(cls):
        cls.server.should_exit = True
        cls.thread.join(timeout=3)
        cls.sock.close()

    def request(self, route, body=None, **headers):
        conn = http.client.HTTPConnection("127.0.0.1", self.port, timeout=10)
        values = {"Content-Type": "application/json", "X-CipherLab": "1", **headers}
        conn.request(
            "GET" if body is None else "POST",
            route,
            None if body is None else json.dumps(body),
            values,
        )
        response = conn.getresponse()
        data = response.read()
        conn.close()
        return response, data

    def test_static_ui(self):
        response, data = self.request("/")
        self.assertEqual(response.status, 200)
        self.assertIn(b"app.js", data)
        self.assertIn("frame-ancestors 'none'", response.headers["Content-Security-Policy"])
        self.assertEqual(response.headers["Cache-Control"], "no-store")
        self.assertEqual(self.request("/app.js")[0].status, 200)

    def test_browser_boundaries(self):
        self.assertEqual(self.request("/api/status", Host="other.test")[0].status, 403)
        self.assertEqual(self.request("/api/keys", {}, Origin="https://other.test")[0].status, 403)
        self.assertEqual(self.request("/api/classic", {}, **{"X-CipherLab": ""})[0].status, 415)

    def test_invalid_input_is_redacted(self):
        response, data = self.request("/api/aes", {"password": "SECRET-SHOULD-NEVER-BE-REFLECTED"})
        self.assertEqual(response.status, 422)
        self.assertNotIn(b"SECRET", data)

    def test_binary_interoperation(self):
        pwd = "example passphrase 123"
        raw = b"\x00\xff\xfeBinary"
        response, data = self.request(
            "/api/aes", {"binary": True, "password": pwd, "data": crypto.encode(raw)}
        )
        self.assertEqual(response.status, 200)
        value = json.loads(data)["text"]
        self.assertEqual(crypto.unseal(crypto.decode(value), pwd), raw)
        response, data = self.request(
            "/api/aes", {"binary": True, "password": pwd, "decrypt": True, "data": value}
        )
        self.assertEqual(crypto.decode(json.loads(data)["text"]), raw)

    def test_failure_does_not_return_plaintext(self):
        body = {
            "data": crypto.encode(crypto.seal(b"demo plaintext", "test passphrase abc")),
            "password": "incorrect password",
            "decrypt": True,
        }
        response, data = self.request("/api/aes", body)
        self.assertEqual(response.status, 400)
        self.assertNotIn(b"demo plaintext", data)
        self.assertNotIn(b"incorrect password", data)
