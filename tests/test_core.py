"""Known-answer, round-trip, persistence and failure-path tests."""

import json
import os
import sqlite3
import tempfile
import unittest
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
from unittest.mock import patch

from cipherlab import classic, crypto, notes
from cipherlab.__main__ import parser, run

PHRASE = "demo words for a test only"


class Historical(unittest.TestCase):
    def test_caesar_wrap_case_and_unicode(self):
        result = classic.transform("caesar", "Hello, Z! বাংলা", "3")
        self.assertEqual(result["text"], "Khoor, C! বাংলা")
        self.assertEqual(len(result["steps"]), 6)
        self.assertEqual(result["steps"][-1]["dst"], "C")

    def test_vigenere(self):
        self.assertEqual(
            classic.transform("vigenere", "ATTACK AT DAWN", "LEMON")["text"], "LXFOPV EF RNHR"
        )

    def test_playfair(self):
        trace = classic.transform("playfair", "Hide the gold in the tree stump", "playfair example")
        self.assertEqual(trace["text"], "BMODZBXDNABEKUDMUIXMMOUVIF")
        plain = classic.transform("playfair", trace["text"], "playfair example", True)["text"]
        self.assertEqual(plain, "HIDETHEGOLDINTHETREXESTUMP")
        self.assertEqual(
            "".join(s["src"] for s in classic.transform("playfair", "XXJ")["steps"]), "XQXI"
        )

    def test_rail_fence(self):
        text = "WEAREDISCOVEREDFLEEATONCE"
        self.assertEqual(classic.transform("rail", text)["text"], "WECRLTEERDSOEEFEAOCAIVDEN")
        for rails in range(2, 9):
            original = "a b!🏠\n0"
            out = classic.transform("rail", original, str(rails))
            for s in out["steps"]:
                self.assertEqual(original[s["fromIndex"]], out["text"][s["toIndex"]])
            self.assertEqual(
                classic.transform("rail", out["text"], str(rails), True)["text"], original
            )

    def test_enigma_model_and_turnover(self):
        self.assertEqual(classic.transform("enigma", "AAAAA")["text"], "BDZGO")
        self.assertEqual(classic.transform("enigma", "HELLOWORLD")["text"], "ILBDAAMTAZ")
        steps = classic.transform("enigma", "ABC", "ADU")["steps"]
        self.assertEqual([s["positions"] for s in steps], ["ADV", "AEW", "BFX"])

    def test_reversible(self):
        for algo in ("caesar", "vigenere", "rail", "enigma"):
            for text in ("", "Hello, Z!", "öröm 😎", "X" * 800):
                with self.subTest(algo=algo):
                    cipher = classic.transform(algo, text)["text"]
                    self.assertEqual(classic.transform(algo, cipher, decrypt=True)["text"], text)

    def test_invalid_key_or_ciphertext(self):
        for algo, key in [
            ("caesar", "-1"),
            ("caesar", "26"),
            ("rail", "1"),
            ("playfair", "!"),
            ("enigma", "ABC1"),
            ("vigenere", "x5"),
            ("unknown", ""),
        ]:
            with self.assertRaises(ValueError):
                classic.transform(algo, "TEST", key)
        with self.assertRaises(ValueError):
            classic.transform("playfair", "ABC", "KEY", True)


class Modern(unittest.TestCase):
    def test_envelopes(self):
        plain = bytes(range(256))
        one, two = crypto.seal(plain, PHRASE), crypto.seal(plain, PHRASE)
        self.assertNotEqual(one, two)
        self.assertEqual(len(one), len(plain) + crypto.OVERHEAD)
        self.assertEqual(crypto.unseal(one, PHRASE), plain)
        self.assertEqual(crypto.unseal(crypto.seal(b"", PHRASE), PHRASE), b"")

    def test_modified_or_incomplete_data(self):
        packet = crypto.seal(b"demo", PHRASE)
        with self.assertRaisesRegex(ValueError, "Authentication failed"):
            crypto.unseal(packet, "wrong passphrase")
        for index in (0, 5, 21, 33, -1):
            changed = bytearray(packet)
            changed[index] ^= 1
            with self.assertRaises(ValueError):
                crypto.unseal(bytes(changed), PHRASE)
        with self.assertRaises(ValueError):
            crypto.unseal(packet[:20], PHRASE)
        with self.assertRaises(ValueError):
            crypto.seal(b"", "short")

    def test_digests(self):
        expected = "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad"
        self.assertTrue(crypto.digest(b"abc", "sha256", expected.upper())["match"])
        self.assertFalse(crypto.digest(b"abC", "sha256", expected)["match"])
        self.assertEqual(len(crypto.digest(b"abc", "sha512")["text"]), 128)
        with self.assertRaises(ValueError):
            crypto.digest(b"", "sha256", "incomplete")

    def test_rsa(self):
        keys = crypto.keypair("rsa")
        value = "Hello, Budapest! 🏠"
        cipher = crypto.public_operation("encrypt", value.encode(), keys["public"])["text"]
        self.assertEqual(
            crypto.public_operation("decrypt", cipher.encode(), keys["private"])["text"], value
        )
        with self.assertRaises(ValueError):
            crypto.public_operation("encrypt", b"x" * 319, keys["public"])
        with self.assertRaises(ValueError):
            crypto.public_operation("decrypt", b"broken", keys["private"])

    def test_ed25519(self):
        pair = crypto.keypair("ed25519")
        sig = crypto.public_operation("sign", b"one", pair["private"])["text"]
        self.assertTrue(crypto.public_operation("verify", b"one", pair["public"], sig)["match"])
        self.assertFalse(crypto.public_operation("verify", b"two", pair["public"], sig)["match"])
        self.assertFalse(
            crypto.public_operation("verify", b"one", crypto.keypair("ed25519")["public"], sig)[
                "match"
            ]
        )

    def test_export_import(self):
        pair = crypto.keypair("ed25519")
        raw = crypto.encode(crypto.seal(pair["private"].encode(), PHRASE))
        self.assertEqual(crypto.import_pair("ed25519", PHRASE, raw), pair)
        with self.assertRaises(ValueError):
            crypto.import_pair("rsa", PHRASE, raw)

    def test_password_options(self):
        self.assertTrue(crypto.make_password(48, False, False, True, False).isdigit())
        value = crypto.make_password(80)
        self.assertEqual(len(value), 80)
        for check in (str.isupper, str.islower, str.isdigit, lambda c: not c.isalnum()):
            self.assertTrue(any(check(c) for c in value))
        with self.assertRaises(ValueError):
            crypto.make_password(24, False, False, False, False)

    def test_encrypted_notebook(self):
        with tempfile.TemporaryDirectory() as d, patch.dict(os.environ, {"CIPHERLAB_HOME": d}):
            text = "Private notebook sample 123"
            num = notes.save(text, PHRASE)
            self.assertEqual(notes.list_notes()[0]["id"], num)
            db = sqlite3.connect(Path(d) / "notes.sqlite3")
            contents = db.execute("SELECT content FROM notes").fetchone()[0]
            db.close()
            self.assertNotIn(text.encode(), contents)
            self.assertNotIn(PHRASE.encode(), contents)
            with self.assertRaises(ValueError):
                notes.open_note(num, "wrong password", True)
            self.assertEqual(notes.open_note(num, PHRASE), text)
            notes.open_note(num, PHRASE, True)
            self.assertEqual(notes.list_notes(), [])


class CommandLine(unittest.TestCase):
    def call(self, *args):
        buf = StringIO()
        with patch("getpass.getpass", return_value=PHRASE), redirect_stdout(buf):
            run(parser().parse_args([str(a) for a in args]))
        return buf.getvalue()

    def test_trace(self):
        result = json.loads(self.call("classic", "caesar", "ABC", "--trace"))
        self.assertEqual(result["text"], "DEF")

    def test_files_and_no_clobber(self):
        with tempfile.TemporaryDirectory() as d:
            src, encrypted, restored = [
                Path(d) / filename for filename in ("abc", "test.clab", "restored")
            ]
            src.write_bytes(b"abc")
            self.call("seal", src, encrypted)
            self.assertEqual(crypto.unseal(encrypted.read_bytes(), PHRASE), b"abc")
            self.call("open", encrypted, restored)
            self.assertEqual(restored.read_bytes(), b"abc")
            self.assertEqual(restored.stat().st_mode & 0o777, 0o600)
            with self.assertRaises(FileExistsError):
                self.call("open", encrypted, src)
            self.assertEqual(self.call("hash", src), self.call("hash", restored))

    def test_signature_round_trip(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d)
            msg, sig = path / "msg", path / "result.sig"
            msg.write_bytes(b"msg")
            self.call("keygen", "ed25519", path / "test")
            self.call("sign", path / "test.private.clab", msg, sig)
            self.assertIn("verified", self.call("verify", path / "test.public.pem", msg, sig))
            msg.write_bytes(b"other")
            with self.assertRaises(ValueError):
                self.call("verify", path / "test.public.pem", msg, sig)
