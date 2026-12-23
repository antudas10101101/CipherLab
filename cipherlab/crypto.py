"""Primitives shared by the GUI and CLI. Binary envelopes use versioned headers."""

import base64
import hashlib
import hmac
import secrets
import string
from threading import BoundedSemaphore

from cryptography.exceptions import InvalidSignature, InvalidTag
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives import serialization as ser
from cryptography.hazmat.primitives.asymmetric import ed25519, padding, rsa
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.argon2 import Argon2id

MAGIC = b"CLAB\x01"
OVERHEAD = len(MAGIC) + 16 + 12 + 16
LIMIT = 16 * 1024 * 1024
KDF_SLOTS = BoundedSemaphore(2)


def encode(data: bytes) -> str:
    return base64.b64encode(data).decode("ascii")


def decode(value: str) -> bytes:
    try:
        return base64.b64decode(value.strip(), validate=True)
    except ValueError:
        raise ValueError("Enter valid Base64 data.") from None


def derive(password: str, salt: bytes) -> bytes:
    if not password or len(password.encode()) > 1024:
        raise ValueError("Use a passphrase between 1 and 1,024 UTF-8 bytes.")
    with KDF_SLOTS:
        return Argon2id(salt=salt, length=32, iterations=3, lanes=4, memory_cost=65536).derive(
            password.encode()
        )


def seal(data: bytes, password: str) -> bytes:
    if len(password) < 12:
        raise ValueError("Choose a passphrase of at least 12 characters.")
    salt, nonce = secrets.token_bytes(16), secrets.token_bytes(12)
    header = MAGIC + salt + nonce
    return header + AESGCM(derive(password, salt)).encrypt(nonce, data, header)


def unseal(data: bytes, password: str) -> bytes:
    if not data.startswith(MAGIC) or len(data) < OVERHEAD:
        raise ValueError("Expected a complete CipherLab v1 envelope.")
    start = len(MAGIC)
    header = data[: start + 28]
    key = derive(password, header[start : start + 16])
    try:
        return AESGCM(key).decrypt(header[-12:], data[len(header) :], header)
    except InvalidTag:
        raise ValueError(
            "Authentication failed. Check the passphrase and the encrypted data."
        ) from None


def digest(data: bytes, algo: str, expected: str = "") -> dict:
    if algo not in ("sha256", "sha512"):
        raise ValueError("Choose SHA-256 or SHA-512.")
    actual = hashlib.new(algo, data).hexdigest()
    reference = expected.strip().lower()
    if reference and (
        len(reference) != len(actual) or any(c not in string.hexdigits for c in reference)
    ):
        raise ValueError(f"Expected {len(actual)} hexadecimal characters.")
    return {"text": actual, "match": hmac.compare_digest(actual, reference) if reference else None}


def make_password(length=24, upper=True, lower=True, numbers=True, symbols=True):
    groups = [
        s
        for s, use in [
            (string.ascii_uppercase, upper),
            (string.ascii_lowercase, lower),
            (string.digits, numbers),
            ("!@#$%^&*_-+=?.,:", symbols),
        ]
        if use
    ]
    if not groups or not 12 <= length <= 128:
        raise ValueError("Choose at least one group and a length between 12 and 128.")
    pool = "".join(groups)
    while True:
        password = "".join(secrets.choice(pool) for _ in range(length))
        if all(any(c in group for c in password) for group in groups):
            return password


def keypair(kind: str) -> dict:
    if kind == "rsa":
        private = rsa.generate_private_key(public_exponent=65537, key_size=3072)
    elif kind == "ed25519":
        private = ed25519.Ed25519PrivateKey.generate()
    else:
        raise ValueError("Unknown key type.")
    return {
        "private": private.private_bytes(
            ser.Encoding.PEM, ser.PrivateFormat.PKCS8, ser.NoEncryption()
        ).decode(),
        "public": private.public_key()
        .public_bytes(ser.Encoding.PEM, ser.PublicFormat.SubjectPublicKeyInfo)
        .decode(),
    }


def load_key(pem, kind, private):
    try:
        if private:
            key = ser.load_pem_private_key(pem.encode(), password=None)
            expected = rsa.RSAPrivateKey if kind == "rsa" else ed25519.Ed25519PrivateKey
        else:
            key = ser.load_pem_public_key(pem.encode())
            expected = rsa.RSAPublicKey if kind == "rsa" else ed25519.Ed25519PublicKey
        if not isinstance(key, expected) or (kind == "rsa" and not 2048 <= key.key_size <= 4096):
            raise ValueError
        return key
    except (ValueError, TypeError):
        side = "private" if private else "public"
        raise ValueError(f"Provide a valid {kind.upper()} {side} key in PEM format.") from None


def public_operation(op: str, data: bytes, pem: str, signature: str = "") -> dict:
    if op in ("sign", "verify"):
        key = load_key(pem, "ed25519", op == "sign")
        if op == "sign":
            return {"text": encode(key.sign(data))}
        try:
            key.verify(decode(signature), data)
            return {"match": True}
        except InvalidSignature:
            return {"match": False}
    if op not in ("encrypt", "decrypt"):
        raise ValueError("Unknown operation.")
    key = load_key(pem, "rsa", op == "decrypt")
    scheme = padding.OAEP(mgf=padding.MGF1(hashes.SHA256()), algorithm=hashes.SHA256(), label=None)
    if op == "encrypt":
        maximum = (key.key_size + 7) // 8 - 66
        if len(data) > maximum:
            raise ValueError(
                f"This key supports up to {maximum} bytes with OAEP. Use AES for longer messages."
            )
        return {"text": encode(key.encrypt(data, scheme))}
    try:
        return {"text": key.decrypt(decode(data.decode()), scheme).decode()}
    except ValueError:
        raise ValueError("Could not decrypt. Check the RSA private key and ciphertext.") from None


def import_pair(kind: str, password: str, data: str) -> dict:
    pem = unseal(decode(data), password).decode()
    key = load_key(pem, kind, True)
    public = key.public_key().public_bytes(ser.Encoding.PEM, ser.PublicFormat.SubjectPublicKeyInfo)
    return {"private": pem, "public": public.decode()}
