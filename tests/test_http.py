"""Exercise the real loopback server without extra test dependencies."""

import hashlib
import http.client
import json
import os
import socket
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest.mock import patch

import uvicorn

from cipherlab import __version__, crypto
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
        conn = http.client.HTTPConnection("127.0.0.1", self.port, timeout=30)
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

    def test_request_policies_apply_to_rejections(self):
        for route, body, headers, expected in [
            ("/api/status", None, {"Sec-Fetch-Site": "cross-site"}, 403),
            ("/api/keys", {"kind": "rsa"}, {"Content-Type": "text/plain"}, 415),
            ("/api/password", {"extra": "p" * 65536}, {}, 413),
            ("/api/keys", {"kind": "invalid"}, {}, 422),
            (
                "/api/classic",
                {"algorithm": "caesar", "key": "3", "text": "z", "decrypt": "false"},
                {},
                422,
            ),
            ("/api/hash", {"data": "", "algo": "sha256", "extra": False}, {}, 422),
            ("/api/notes", {"op": "open", "id": -5, "password": "hidden"}, {}, 422),
            ("/api/public", {"op": "sign", "data": "test", "pem": "not a key"}, {}, 400),
            ("/docs", None, {}, 404),
            ("/openapi.json", None, {}, 404),
        ]:
            with self.subTest(route=route, status=expected):
                response, payload = self.request(route, body, **headers)
                self.assertEqual(response.status, expected)
                self.assertEqual(response.headers["Cache-Control"], "no-store")
                self.assertEqual(response.headers["Referrer-Policy"], "no-referrer")
                self.assertEqual(response.headers["X-Content-Type-Options"], "nosniff")
                self.assertEqual(response.headers["X-Frame-Options"], "DENY")
                self.assertNotIn("unsafe-inline", response.headers["Content-Security-Policy"])
                self.assertNotIn(b"hidden", payload)

    def test_local_status_and_no_external_redirect(self):
        origin = f"http://127.0.0.1:{self.port}"
        response, data = self.request(
            "/api/status", Origin=origin, **{"Sec-Fetch-Site": "same-origin"}
        )
        self.assertEqual(response.status, 200)
        self.assertEqual(json.loads(data), {"version": __version__})
        self.assertNotIn("Access-Control-Allow-Origin", response.headers)
        self.assertNotIn("Set-Cookie", response.headers)

    def test_library_errors_are_redacted(self):
        with patch("cipherlab.crypto.digest", side_effect=ValueError("internal detail")):
            response, data = self.request("/api/hash", {"algo": "sha256", "data": "example"})
        self.assertEqual(response.status, 400)
        self.assertNotIn(b"internal detail", data)

    def test_private_export_rejected_and_public_export_roundtrip(self):
        response, payload = self.request("/api/keys", {"kind": "ed25519"})
        self.assertEqual(response.status, 200)
        key = json.loads(payload)
        for side, status in [("private", 400), ("public", 200)]:
            response, data = self.request(
                "/api/export-public", {"kind": "ed25519", "pem": key[side]}
            )
            self.assertEqual(response.status, status)
            self.assertNotIn(b"PRIVATE KEY", data)
            if side == "public":
                self.assertEqual(json.loads(data)["text"], key[side])
        password = "a safe test string"
        encoded = crypto.encode(crypto.seal(key["private"].encode(), password))
        response, data = self.request(
            "/api/import", {"kind": "ed25519", "password": password, "data": encoded}
        )
        self.assertEqual(response.status, 200)
        self.assertEqual(json.loads(data), key)

    def test_note_lifecycle_with_isolated_database(self):
        with (
            tempfile.TemporaryDirectory() as folder,
            patch.dict(os.environ, {"CIPHERLAB_HOME": folder}),
        ):
            password = "example notebook phrase"
            record = "Private example σελίδα"
            response, data = self.request(
                "/api/notes", {"op": "save", "password": password, "text": record}
            )
            self.assertEqual(response.status, 200)
            number = json.loads(data)["id"]
            self.assertEqual(set(json.loads(self.request("/api/notes")[1])[0]), {"id", "created"})
            params = {"op": "delete", "id": number, "password": password}
            self.assertEqual(
                self.request("/api/notes", {**params, "password": "wrong"})[0].status, 400
            )
            response, data = self.request("/api/notes", {**params, "op": "open"})
            self.assertEqual(json.loads(data)["text"], record)
            self.assertEqual(self.request("/api/notes", params)[0].status, 200)
            self.assertEqual(json.loads(self.request("/api/notes")[1]), [])

    def test_notebook_errors_do_not_leak_paths(self):
        with (
            tempfile.TemporaryDirectory() as folder,
            patch.dict(os.environ, {"CIPHERLAB_HOME": folder}),
        ):
            (Path(folder) / "notes.sqlite3").write_bytes(b"malformed")
            response, data = self.request("/api/notes")
            self.assertEqual(response.status, 503)
            self.assertNotIn(folder.encode(), data)
            self.assertNotIn(b"malformed", data)

    def test_classic_input_limits(self):
        params = {"algorithm": "caesar", "key": "3", "text": "A" * 2000}
        self.assertEqual(self.request("/api/classic", params)[0].status, 200)
        self.assertEqual(
            self.request("/api/classic", {**params, "text": "A" * 2001})[0].status, 400
        )
        params = {"algorithm": "playfair", "key": "DEMO", "text": "A" * 2000}
        encoded = json.loads(self.request("/api/classic", params)[1])["text"]
        self.assertEqual(len(encoded), 4000)
        self.assertEqual(
            self.request("/api/classic", {**params, "text": encoded, "decrypt": True})[0].status,
            200,
        )

    def test_password_options_and_benchmarks(self):
        params = {"upper": False, "lower": False, "symbols": False, "numbers": True, "length": 128}
        result = json.loads(self.request("/api/password", params)[1])["text"]
        self.assertTrue(result.isdigit())
        self.assertEqual(len(result), 128)
        self.assertEqual(self.request("/api/password", {**params, "numbers": False})[0].status, 400)
        for n in (1, 64, 1024):
            rows = json.loads(self.request("/api/benchmark", {"size": n})[1])
            self.assertEqual(len(rows), 4)
            self.assertTrue(all(row["us"] > 0 for row in rows))
        self.assertEqual(self.request("/api/benchmark", {"size": 2})[0].status, 422)

    def test_binary_size_boundary(self):
        raw = bytes(range(256)) * (crypto.LIMIT // 256)
        params = {"data": crypto.encode(raw), "binary": True, "password": "size boundary test"}
        response, sealed = self.request("/api/aes", params)
        self.assertEqual(response.status, 200)
        encoded = json.loads(sealed)["text"]
        self.assertEqual(len(crypto.decode(encoded)), crypto.LIMIT + crypto.OVERHEAD)
        response, opened = self.request("/api/aes", {**params, "data": encoded, "decrypt": True})
        self.assertEqual(response.status, 200)
        self.assertEqual(crypto.decode(json.loads(opened)["text"]), raw)
        response, payload = self.request(
            "/api/hash", {"data": params["data"], "binary": True, "algo": "sha256"}
        )
        self.assertEqual(json.loads(payload)["text"], hashlib.sha256(raw).hexdigest())
        response, data = self.request("/api/aes", {**params, "data": crypto.encode(raw + b"x")})
        self.assertEqual(response.status, 400)
        self.assertIn(b"16 MiB", data)
