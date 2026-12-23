"""Regression cases for CLI data fidelity, notebook storage and key handling."""

import hashlib
import io
import os
import stat
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch

from cipherlab import classic, crypto, notes
from cipherlab.__main__ import main, parser, passphrase, run

PHRASE = "a local test only phrase"


class CommandRegression(unittest.TestCase):
    def invoke(self, *args, data=b""):
        return subprocess.run(
            [sys.executable, "-m", "cipherlab", *args],
            check=False,
            input=data,
            capture_output=True,
            timeout=15,
            start_new_session=True,
        )

    def test_pipe_is_lossless(self):
        for algo in ("caesar", "rail", "vigenere", "enigma"):
            with self.subTest(algo=algo):
                data = "বাংলা\r\nHello, café!\x00".encode()
                encrypted = self.invoke("classic", algo, data=data)
                self.assertEqual(encrypted.returncode, 0)
                recovered = self.invoke("classic", algo, "-d", data=encrypted.stdout)
                self.assertEqual(recovered.stdout, data)

    def test_stdin_hash_check_and_failure(self):
        data = bytes(range(256))
        digest = hashlib.sha512(data).hexdigest()
        result = self.invoke("hash", "--algorithm", "sha512", "--check", digest.upper(), data=data)
        self.assertEqual(result.stdout.strip(), digest.encode())
        bad = self.invoke("hash", "--check", "0" * 64, data=data)
        self.assertNotEqual(bad.returncode, 0)
        self.assertFalse(bad.stdout)
        self.assertIn(b"mismatch", bad.stderr)

    def test_non_interactive_input_fails_closed(self):
        with tempfile.TemporaryDirectory() as directory:
            plain, sealed = Path(directory) / "example", Path(directory) / "output"
            plain.write_bytes(b"demo")
            result = self.invoke("seal", plain, sealed, data=((PHRASE + "\n") * 2).encode())
            self.assertNotEqual(result.returncode, 0)
            self.assertIn(b"interactive terminal", result.stderr)
            self.assertNotIn(PHRASE.encode(), result.stderr)
            self.assertFalse(sealed.exists())

    def test_mismatched_confirmation(self):
        with (
            patch("getpass.getpass", side_effect=[PHRASE, PHRASE + "!"]),
            self.assertRaisesRegex(ValueError, "match"),
        ):
            passphrase(True)

    def test_terminal_display_and_output_limits(self):
        terminal = io.StringIO()
        with patch.object(terminal, "isatty", return_value=True), redirect_stdout(terminal):
            run(parser().parse_args(["classic", "caesar", "abc"]))
            run(parser().parse_args(["classic", "caesar", "abc\n"]))
            self.assertEqual(terminal.getvalue(), "def\ndef\n")
            with self.assertRaisesRegex(ValueError, "input characters"):
                run(parser().parse_args(["classic", "caesar", "x" * 2001]))

    def test_key_prefix_cannot_overwrite_an_existing_key(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "alice.public.pem"
            path.write_bytes(b"keep")
            with self.assertRaisesRegex(ValueError, "unused key prefix"):
                run(parser().parse_args(["keygen", "ed25519", str(Path(d) / "alice")]))
            self.assertEqual(path.read_bytes(), b"keep")
            self.assertFalse((Path(d) / "alice.private.clab").exists())

    def test_launch_binds_only_loopback_and_respects_browser_flag(self):
        # Inspect the socket supplied to uvicorn without opening the real browser.
        with (
            patch("cipherlab.__main__.socket.socket") as socket,
            patch("uvicorn.Server") as server,
            patch("cipherlab.__main__.Timer") as timer,
        ):
            sock = socket.return_value.__enter__.return_value
            run(parser().parse_args(["serve", "--port", "9231", "--no-browser"]))
            sock.bind.assert_called_once_with(("127.0.0.1", 9231))
            timer.return_value.start.assert_not_called()
            self.assertFalse(server.call_args.args[0].proxy_headers)
            self.assertFalse(server.call_args.args[0].access_log)
            server.return_value.run.assert_called_once_with(sockets=[sock])
            run(parser().parse_args(["serve"]))
            timer.return_value.start.assert_called_once()
            self.assertEqual(timer.return_value.cancel.call_count, 2)

    def test_password_cli_and_error_exit(self):
        output = io.StringIO()
        with (
            patch.object(sys, "argv", ["cipherlab", "password", "--length", "42"]),
            redirect_stdout(output),
        ):
            main()
        self.assertEqual(len(output.getvalue().strip()), 42)
        with (
            patch.object(sys, "argv", ["cipherlab", "password", "--length", "2"]),
            self.assertRaisesRegex(SystemExit, "CipherLab"),
        ):
            main()

    def test_rsa_binary_round_trip(self):
        with (
            tempfile.TemporaryDirectory() as directory,
            patch("getpass.getpass", return_value=PHRASE),
        ):
            folder = Path(directory)
            pair = crypto.keypair("rsa")
            public, private = folder / "public.pem", folder / "private.clab"
            public.write_text(pair["public"])
            private.write_bytes(crypto.seal(pair["private"].encode(), PHRASE))
            src, enc, dst = folder / "input", folder / "encrypted", folder / "restored"
            src.write_bytes(bytes(range(256)) + b"\0" * 62)
            run(parser().parse_args(["rsa-encrypt", str(public), str(src), str(enc)]))
            run(parser().parse_args(["rsa-decrypt", str(private), str(enc), str(dst)]))
            self.assertEqual(src.read_bytes(), dst.read_bytes())
            self.assertEqual(stat.S_IMODE(dst.stat().st_mode), 0o600)
            with self.assertRaisesRegex(ValueError, "binary file"):
                crypto.public_operation("decrypt", enc.read_bytes(), pair["private"])
            enc.write_text("invalid data")
            dst.unlink()
            with self.assertRaisesRegex(ValueError, "Could not decrypt"):
                run(parser().parse_args(["rsa-decrypt", str(private), str(enc), str(dst)]))
            self.assertFalse(dst.exists())

    def test_size_rejected_before_password_or_write(self):
        with tempfile.TemporaryDirectory() as directory, patch("getpass.getpass") as prompt:
            src, dst = Path(directory) / "src", Path(directory) / "dst"
            with src.open("wb") as stream:
                stream.truncate(crypto.LIMIT + 1)
            for args in [["seal", str(src), str(dst)], ["sign", str(src), str(src), str(dst)]]:
                with self.assertRaisesRegex(ValueError, "limit"):
                    run(parser().parse_args(args))
            prompt.assert_not_called()
            self.assertFalse(dst.exists())

    def test_invalid_port_length_and_key(self):
        for args in [
            ["serve", "--port", "0"],
            ["serve", "--port", "65536"],
            ["password", "--length", "11"],
            ["classic", "caesar", "x", "-k", "abc"],
        ]:
            with self.assertRaises(ValueError):
                run(parser().parse_args(args))


class NotebookRegression(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        home = Path(tmp.name) / "notebook"
        self.path = home / "notes.sqlite3"
        self.patch = patch.dict(os.environ, {"CIPHERLAB_HOME": str(home)})
        self.patch.start()
        self.addCleanup(self.patch.stop)

    def test_permissions_are_private_and_old_files_are_tightened(self):
        number = notes.save("old record", PHRASE)
        self.assertEqual(stat.S_IMODE(self.path.parent.stat().st_mode), 0o700)
        self.assertEqual(stat.S_IMODE(self.path.stat().st_mode), 0o600)
        self.path.chmod(0o644)
        self.assertEqual(notes.open_note(number, PHRASE), "old record")
        self.assertEqual(stat.S_IMODE(self.path.stat().st_mode), 0o600)

    def test_refuse_shared_directory(self):
        self.path.parent.mkdir()
        self.path.parent.chmod(0o770)
        with self.assertRaises(notes.NotebookUnavailable):
            notes.list_notes()
        self.assertFalse(self.path.exists())

    def test_refuse_linked_database(self):
        self.path.parent.mkdir()
        original = self.path.with_name("unrelated")
        original.write_bytes(b"keep unchanged")
        original.chmod(0o644)
        for link in (self.path.symlink_to, self.path.hardlink_to):
            link(original)
            with self.assertRaises(notes.NotebookUnavailable):
                notes.list_notes()
            self.assertEqual(stat.S_IMODE(original.stat().st_mode), 0o644)
            self.assertEqual(original.read_bytes(), b"keep unchanged")
            self.path.unlink()

    def test_corrupt_record_not_deleted(self):
        number = notes.save("hello", PHRASE)
        with notes.connection() as db:
            db.execute("UPDATE notes SET content=? WHERE id=?", (b"incomplete", number))
        with self.assertRaises(ValueError):
            notes.open_note(number, PHRASE, True)
        self.assertEqual([row["id"] for row in notes.list_notes()], [number])

    def test_missing_and_blank_notes(self):
        with self.assertRaisesRegex(ValueError, "Write a note"):
            notes.save("  \n", PHRASE)
        with self.assertRaisesRegex(ValueError, "not found"):
            notes.open_note(1, PHRASE)
        self.assertEqual(notes.list_notes(), [])


class InputRegression(unittest.TestCase):
    def test_reject_unsupported_options(self):
        for fn, args in [
            (crypto.keypair, ("unknown",)),
            (crypto.digest, (b"", "unknown")),
            (crypto.public_operation, ("unknown", b"", "")),
            (crypto.load_key, ("", "unknown", False)),
            (classic.transform, ("rail", "hi", "2" * 65)),
        ]:
            with self.subTest(operation=fn.__name__), self.assertRaises(ValueError):
                fn(*args)

    def test_import_only_returns_parsed_key(self):
        pair = crypto.keypair("ed25519")
        sealed = crypto.seal((pair["private"] + "unrelated content").encode(), PHRASE)
        self.assertEqual(crypto.import_pair("ed25519", PHRASE, crypto.encode(sealed)), pair)

    def test_passphrase_bytes_and_empty_file(self):
        password = "🔐" * 256
        envelope = crypto.seal(b"", password)
        self.assertEqual(len(envelope), crypto.OVERHEAD)
        self.assertEqual(crypto.unseal(envelope, password), b"")
        with self.assertRaises(ValueError):
            crypto.seal(b"demo", password + "a")

    def test_public_export_is_canonical(self):
        pair = crypto.keypair("ed25519")
        self.assertEqual(
            crypto.export_public("ed25519", pair["public"] + "unrelated content"), pair["public"]
        )
        for kind, pem in [("ed25519", pair["private"]), ("rsa", pair["public"])]:
            with self.assertRaises(ValueError):
                crypto.export_public(kind, pem)

    def test_strict_base64(self):
        self.assertEqual(crypto.decode(" YQ==\r\n"), b"a")
        for text in ["YQ", "Y Q==", "YQ===", "YR==", "☁"]:
            with self.assertRaises(ValueError):
                crypto.decode(text)
