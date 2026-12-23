# Security and file formats

CipherLab is educational software for a trusted, single-user machine. It has not been independently audited. Practice with non-sensitive data and keep backups of anything you encrypt. Historical ciphers do not protect secrets.

## Local boundaries

- The launcher binds to IPv4 loopback. Keep the service on this computer. Do not expose it through a network proxy, public web server or port forward.
- Most operations send inputs, including passphrases and key material, through HTTP on loopback to the local Python process. The secure channel demonstration uses browser Web Crypto. It is a simulation with one shared key, no network peer, key exchange, or replay protection.
- The server checks the host, origin and browser fetch metadata, requires a custom header for POST requests, rejects oversized bodies and disables access logging. Other local processes can still make requests. There is no multi-user authentication.
- Sensitive values may remain in process memory, swap, browser extensions, clipboard history or downloaded files. No memory erasure guarantee is made. Shut the service down when you finish.
- The notebook defaults to `~/.local/share/cipherlab/notes.sqlite3`. Set `CIPHERLAB_HOME` to choose another directory. Only the ID, UTC timestamp and encrypted envelope are persisted. Approximate sizes and timing remain observable. Back up the database while the server is stopped. Deleting a record does not securely erase storage.
- The browser stores theme preferences and solved exercise numbers in local storage. Plaintext drafts are discarded on navigation. Key pairs are kept in page state until cleared or the page is reloaded or closed. Save an encrypted private-key backup before leaving.
- File downloads may include identifying filenames. Encryption leaves the original in place. The v1 envelope length reveals the plaintext length. Keep passphrases, keys, notebooks, downloads and test data out of source control.

## CipherLab v1

The same binary envelope is used by file encryption, private-key exports and stored notes. Text mode encodes the complete envelope with standard Base64.

| Offset | Bytes | Contents |
| --- | --- | --- |
| 0 | 5 | ASCII CLAB followed by version byte 0x01 |
| 5 | 16 | Random salt |
| 21 | 12 | Random nonce |
| 33 | N | AES-256-GCM ciphertext |
| 33 + N | 16 | Authentication tag |

The first 33 bytes are authenticated as associated data. A fresh salt and nonce are generated for each encryption. Passphrases are encoded as UTF-8 without normalization. Argon2id uses 65,536 KiB of memory, three iterations, four lanes and a 32-byte output. The interface requires at least 12 characters for new passphrases. Choose long, unique passphrases. There is no recovery service.

The GUI and CLI read whole envelopes in memory. Plaintext file encryption is limited to 16 MiB. The CLI can stream SHA checksums for larger files. The reader releases data only after successful authentication. Format changes require a new version byte.

## Public keys and signatures

- Public keys are PEM SubjectPublicKeyInfo. Private exports wrap a PKCS#8 PEM inside a CipherLab v1 envelope. Private keys are only protected by a passphrase when exported.
- New RSA keys are 3072 bits with public exponent 65537. RSA-OAEP uses SHA-256, MGF1 with SHA-256, and no label. It handles short UTF-8 messages. Ciphertext is standard Base64.
- Ed25519 signatures are standard Base64 over the exact message bytes. The GUI takes UTF-8 text. Newlines and whitespace matter. Verify a public key through a trusted channel before relying on it.
- Checksum comparison assumes you obtained the expected SHA-256 or SHA-512 digest from a trusted source.

## References

- [Argon2 parameter recommendations, RFC 9106 section 4](https://www.rfc-editor.org/rfc/rfc9106.html#section-4)
- [Authenticated encryption in cryptography](https://cryptography.io/en/stable/hazmat/primitives/aead/)
- [RSA encryption in cryptography](https://cryptography.io/en/stable/hazmat/primitives/asymmetric/rsa/)
- [Ed25519 signatures in cryptography](https://cryptography.io/en/stable/hazmat/primitives/asymmetric/ed25519/)
