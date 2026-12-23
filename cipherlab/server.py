"""HTTP interface, intended only for the loopback address on a trusted device."""

import ipaddress
import re
import secrets
from pathlib import Path
from statistics import median
from time import perf_counter_ns
from typing import Literal

from cryptography.exceptions import UnsupportedAlgorithm
from cryptography.hazmat.primitives.ciphers.aead import AESGCM, ChaCha20Poly1305
from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, Field

from . import __version__, classic, crypto, notes

app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
BODY_LIMIT = 24 * 1024 * 1024


def error(message, status=400):
    return JSONResponse({"error": message}, status_code=status)


@app.exception_handler(RequestValidationError)
async def validation_error(request, exc):
    # FastAPI's default detail can echo data from a malformed request.
    return error("Invalid input or size limit exceeded.", 422)


@app.exception_handler(ValueError)
async def user_error(request, exc):
    if type(exc) is ValueError:
        return error(str(exc))
    return error("Invalid data or text encoding.")


@app.exception_handler(UnsupportedAlgorithm)
async def unsupported(request, exc):
    return error("This operation needs a newer cryptography or OpenSSL build.")


@app.middleware("http")
async def local_only(request: Request, call_next):
    host = request.headers.get("host", "")
    if (
        not request.client
        or not ipaddress.ip_address(request.client.host).is_loopback
        or not re.fullmatch(r"(127\.0\.0\.1|localhost)(:[0-9]{1,5})?", host)
    ):
        return error("Local requests only.", 403)
    if request.headers.get("origin", f"http://{host}") != f"http://{host}":
        return error("Unexpected origin.", 403)
    if request.headers.get("sec-fetch-site", "none") not in {"none", "same-origin"}:
        return error("Unexpected request source.", 403)
    if request.method == "POST":
        size = request.headers.get("content-length", "")
        if (
            not size.isdigit()
            or len(size) > 10
            or int(size) > BODY_LIMIT
            or "transfer-encoding" in request.headers
        ):
            return error("Invalid request length.", 413)
        if (
            request.headers.get("content-type", "").split(";")[0] != "application/json"
            or request.headers.get("x-cipherlab") != "1"
        ):
            return error("Expected a CipherLab JSON request.", 415)
    response = await call_next(request)
    response.headers.update(
        {
            "Cache-Control": "no-store",
            "Content-Security-Policy": "default-src 'self'; style-src 'self' 'unsafe-inline'; frame-ancestors 'none'; "
            "base-uri 'none'; form-action 'none'; object-src 'none'",
            "X-Content-Type-Options": "nosniff",
            "Referrer-Policy": "no-referrer",
            "Cross-Origin-Resource-Policy": "same-origin",
            "X-Frame-Options": "DENY",
        }
    )
    return response


class Form(BaseModel):
    model_config = ConfigDict(extra="forbid", hide_input_in_errors=True)


class Classic(Form):
    algorithm: str
    text: str = Field(max_length=4000)
    key: str = Field(max_length=64)
    decrypt: bool = False


@app.post("/api/classic")
def transform(form: Classic):
    if len(form.text) > 2000 and not (form.algorithm == "playfair" and form.decrypt):
        raise ValueError("Use up to 2,000 input characters.")
    return classic.transform(**form.model_dump())


class Payload(Form):
    data: str
    binary: bool = False

    def raw(self, extra=0):
        data = crypto.decode(self.data) if self.binary else self.data.encode()
        if len(data) > crypto.LIMIT + extra:
            raise ValueError("The maximum data size is 16 MiB.")
        return data


class Envelope(Payload):
    password: str = Field(max_length=1024)
    decrypt: bool = False


@app.post("/api/aes")
def aes(form: Envelope):
    if form.decrypt:
        raw = form.raw(crypto.OVERHEAD) if form.binary else crypto.decode(form.data)
        if len(raw) > crypto.LIMIT + crypto.OVERHEAD:
            raise ValueError("The maximum data size is 16 MiB.")
        opened = crypto.unseal(raw, form.password)
        return {"text": crypto.encode(opened) if form.binary else opened.decode()}
    return {"text": crypto.encode(crypto.seal(form.raw(), form.password))}


class Digest(Payload):
    algo: Literal["sha256", "sha512"]
    expected: str = Field(default="", max_length=256)


@app.post("/api/hash")
def digest(form: Digest):
    return crypto.digest(form.raw(), form.algo, form.expected)


class Password(Form):
    length: int = Field(ge=12, le=128)
    upper: bool
    lower: bool
    numbers: bool
    symbols: bool


@app.post("/api/password")
def password(form: Password):
    return {"text": crypto.make_password(**form.model_dump())}


class Kind(Form):
    kind: Literal["rsa", "ed25519"]


@app.post("/api/keys")
def keys(form: Kind):
    return crypto.keypair(form.kind)


class ImportedKey(Kind):
    data: str = Field(max_length=22000)
    password: str = Field(max_length=1024)


@app.post("/api/import")
def import_pair(form: ImportedKey):
    return crypto.import_pair(form.kind, form.password, form.data)


class Operation(Form):
    op: Literal["encrypt", "decrypt", "sign", "verify"]
    data: str = Field(max_length=100000)
    pem: str = Field(max_length=8192)
    signature: str = Field(default="", max_length=512)


@app.post("/api/public")
def public_op(form: Operation):
    return crypto.public_operation(form.op, form.data.encode(), form.pem, form.signature)


class Note(Form):
    op: Literal["save", "open", "delete"]
    text: str = Field(default="", max_length=50000)
    password: str = Field(max_length=1024)
    id: int = Field(default=0, ge=0, le=2**63 - 1)


@app.get("/api/notes")
def list_notes():
    return notes.list_notes()


@app.post("/api/notes")
def note(form: Note):
    if form.op == "save":
        return {"id": notes.save(form.text, form.password)}
    return {"text": notes.open_note(form.id, form.password, form.op == "delete")}


class Sample(Form):
    size: Literal[1, 64, 1024]


@app.post("/api/benchmark")
def benchmark(form: Sample):
    """Compare local API execution times on synthetic inputs only."""
    from hashlib import sha256, sha512

    data = secrets.token_bytes(form.size * 1024)
    aes = AESGCM(AESGCM.generate_key(bit_length=256))
    chacha = ChaCha20Poly1305(ChaCha20Poly1305.generate_key())
    rows = []
    for name, run in [
        ("SHA-256", lambda n: sha256(data).digest()),
        ("SHA-512", lambda n: sha512(data).digest()),
        ("AES-256-GCM", lambda n: aes.encrypt(n, data, None)),
        ("ChaCha20-Poly1305", lambda n: chacha.encrypt(n, data, None)),
    ]:
        times = []
        for _ in range(21):
            nonce = secrets.token_bytes(12)
            start = perf_counter_ns()
            run(nonce)
            times.append((perf_counter_ns() - start) / 1000)
        rows.append({"name": name, "us": median(times[1:])})
    return rows


@app.get("/api/status")
def status():
    return {"version": __version__}


app.mount("/", StaticFiles(directory=Path(__file__).parent / "static", html=True), name="ui")
