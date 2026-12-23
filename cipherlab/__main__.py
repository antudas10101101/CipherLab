"""Run python -m cipherlab --help for the CLI."""

import argparse
import getpass
import hmac
import json
import os
import socket
import sys
import webbrowser
from pathlib import Path
from threading import Timer

from . import __version__, classic, crypto


def passphrase(create=False):
    secret = getpass.getpass("Passphrase: ")
    if create and not hmac.compare_digest(
        secret.encode(), getpass.getpass("Confirm passphrase: ").encode()
    ):
        raise ValueError("Passphrases don't match.")
    return secret


def write_new(path: Path, data: bytes):
    """Fail closed on existing files, including aliases of the input."""
    with open(path, "xb", opener=lambda name, flags: os.open(name, flags, 0o600)) as f:
        f.write(data)


def parser():
    p = argparse.ArgumentParser(prog="python -m cipherlab", description="Local cryptography studio")
    p.add_argument("--version", action="version", version=__version__)
    sub = p.add_subparsers(dest="cmd", required=True)
    gui = sub.add_parser("serve", help="start the local web app")
    gui.add_argument("--port", type=int, default=8765)
    gui.add_argument("--no-browser", action="store_true")
    cipher = sub.add_parser(
        "classic", help="historical demonstration, reads text from stdin if omitted"
    )
    cipher.add_argument("algorithm", choices=classic.DEFAULTS)
    cipher.add_argument("text", nargs="?")
    cipher.add_argument("-k", "--key", help="number, keyword or initial rotor positions")
    cipher.add_argument("-d", "--decrypt", action="store_true")
    cipher.add_argument("--trace", action="store_true", help="emit the visualizer's JSON")
    digest = sub.add_parser("hash", help="hash a file or stdin, optionally check a digest")
    digest.add_argument("file", type=Path, nargs="?")
    digest.add_argument("--algorithm", choices=["sha256", "sha512"], default="sha256")
    digest.add_argument("--check", default="")
    password = sub.add_parser("password", help="generate a password")
    password.add_argument("--length", type=int, default=24)
    for name in ("seal", "open"):
        action = sub.add_parser(name, help="encrypt or decrypt a file with a prompted passphrase")
        action.add_argument("input", type=Path)
        action.add_argument("output", type=Path)
    keygen = sub.add_parser(
        "keygen", help="create a public PEM and passphrase-protected private key"
    )
    keygen.add_argument("kind", choices=("rsa", "ed25519"))
    keygen.add_argument("prefix")
    for name in ("sign", "verify", "rsa-encrypt", "rsa-decrypt"):
        op = sub.add_parser(name, help="use a public PEM or encrypted private .clab key")
        op.add_argument("key", type=Path)
        op.add_argument("input", type=Path)
        op.add_argument("signature" if name == "verify" else "output", type=Path)
    return p


def run(a):
    if a.cmd == "serve":
        import uvicorn

        from .server import app

        if not 1 <= a.port <= 65535:
            raise ValueError("Choose a port from 1 to 65535.")
        config = uvicorn.Config(
            app, host="127.0.0.1", port=a.port, access_log=False, proxy_headers=False
        )
        with socket.socket() as sock:
            sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            sock.bind(("127.0.0.1", a.port))
            sock.listen()
            timer = Timer(0.7, webbrowser.open, args=(f"http://127.0.0.1:{a.port}/",))
            if not a.no_browser:
                timer.start()
            try:
                uvicorn.Server(config).run(sockets=[sock])
            finally:
                timer.cancel()
    elif a.cmd == "classic":
        result = classic.transform(
            a.algorithm, a.text if a.text is not None else sys.stdin.read(), a.key, a.decrypt
        )
        print(json.dumps(result, ensure_ascii=False, indent=2) if a.trace else result["text"])
    elif a.cmd == "hash":
        import hashlib

        if a.file:
            with a.file.open("rb") as f:
                value = hashlib.file_digest(f, a.algorithm).hexdigest()
        else:
            value = hashlib.file_digest(sys.stdin.buffer, a.algorithm).hexdigest()
        if a.check and not hmac.compare_digest(value.encode(), a.check.lower().strip().encode()):
            raise ValueError("Checksum mismatch.")
        print(value)
    elif a.cmd == "password":
        print(crypto.make_password(a.length))
    elif a.cmd in ("seal", "open"):
        encrypt = a.cmd == "seal"
        if a.input.stat().st_size > crypto.LIMIT + (0 if encrypt else crypto.OVERHEAD):
            raise ValueError("File exceeds the 16 MiB limit.")
        result = (crypto.seal if encrypt else crypto.unseal)(
            a.input.read_bytes(), passphrase(encrypt)
        )
        write_new(a.output, result)
    elif a.cmd == "keygen":
        pair = crypto.keypair(a.kind)
        private, public = Path(a.prefix + ".private.clab"), Path(a.prefix + ".public.pem")
        if public.exists() or private.exists():
            raise ValueError("Choose an unused key prefix.")
        write_new(private, crypto.seal(pair["private"].encode(), passphrase(True)))
        write_new(public, pair["public"].encode())
        print(private, public, sep="\n")
    else:
        op = a.cmd.removeprefix("rsa-")
        pem = a.key.read_bytes()
        if op in ("sign", "decrypt"):
            pem = crypto.unseal(pem, passphrase())
        signature = a.signature.read_text() if op == "verify" else ""
        result = crypto.public_operation(op, a.input.read_bytes(), pem.decode(), signature)
        if op == "verify":
            if not result["match"]:
                raise ValueError("Signature is invalid.")
            print("Signature verified.")
        else:
            write_new(a.output, result["text"].encode())


def main():
    try:
        run(parser().parse_args())
    except (ValueError, OSError, EOFError) as error:
        sys.exit(f"CipherLab: {error}")
    except KeyboardInterrupt:
        sys.exit(130)


if __name__ == "__main__":
    main()
