# <img src="ui/mark.svg" width="32" alt=""> CipherLab

A local cryptography studio with an interactive browser interface and a Linux CLI. Step through a historical cipher, sign a message or follow an encrypted packet from sender to receiver.

Version 1.0.1 includes [the test and security review](AUDIT.md). Use sample data on a trusted computer.

## Run on Linux Mint

You need Python 3.11 or newer with venv support. From the project folder run

```bash
bash cipherlab.sh
```

On first launch the script creates a project-local Python environment and installs the pinned, hash-checked wheels in `requirements.lock`. The compiled browser app, icons and fonts are included. Subsequent runs work offline until the dependency lock changes. Node.js is only needed to rebuild the interface.

- Open [127.0.0.1:8765](http://127.0.0.1:8765/) if your browser doesn't open automatically.
- Stop the server with **Ctrl+C** in the terminal.
- If Python reports missing venv support, run `sudo apt install python3-venv` and start the launcher again.
- If the port is taken, use `bash cipherlab.sh serve --port 8766`.
- On a shared computer, review the [security notes](SECURITY.md) before entering any data.

To update an existing Git checkout, stop the server, back up your notebook, then run these commands from the project folder.

```bash
git pull --ff-only
./cipherlab.sh
```

Version 1.0.1 reads the original encrypted files, notes and private-key backups. If you use `CIPHERLAB_HOME`, choose a directory you own with write access restricted to your account.

## Try it in three minutes

1. **Classical ciphers** opens with HELLO WORLD and a shift of 3. Press **Play**, then select a character in the trace. Try **Swap** to decrypt the result.
2. **Secure channel** lets you send Alice’s message to Bob. Deliver it once, enable **Change one bit in transit** and deliver it again. The second message fails authentication.
3. **Digital signatures** lets you generate an Ed25519 key pair and sign text. Use **Try verification** to check it, then edit a character and repeat.
4. **Challenges** contains six short questions with explanations and three badges. Use **Ctrl+K** to jump to a tool.

## What’s included

| Area | Features |
| --- | --- |
| Historical ciphers | Caesar and Vigenère wheels, Playfair square, Rail fence paths and an Enigma I model with step controls |
| Modern crypto | AES-256-GCM with passphrases, RSA-OAEP for short messages, public keys and encrypted private-key backups |
| Hash functions | SHA-256 and SHA-512 for text or files, with checksum comparison |
| Digital signatures | Sign and verify UTF-8 messages using Ed25519 |
| File encryption | Encrypt and restore binary files up to 16 MiB using the same format as the CLI |
| Secure notes | Save passphrase-protected notes locally in SQLite, unlock or delete with the original passphrase |
| Password generator | Choose the length and character groups, then generate a fresh password |
| Learning tools | Secure channel simulation, quizzes, saved progress, and local benchmarks with median times |

The historical tools are for education. Playfair merges I and J, strips nonletters, and inserts X or Q padding. Decryption keeps those extra letters. The Enigma model uses I–II–III, reflector B, ring settings AAA, three configurable starting letters and no plugboard. The channel simulation starts with a shared key and runs inside one browser tab.

## CLI examples

Run `bash cipherlab.sh --help` for the full command list. The launcher accepts relative paths from your current directory. Paths below assume the script is executable. You can also use `bash cipherlab.sh` in place of `./cipherlab.sh`.

```bash
./cipherlab.sh classic caesar "HELLO WORLD" --key 3
# KHOOR ZRUOG
./cipherlab.sh classic vigenere "LXFOPV EF RNHR" --key LEMON --decrypt
./cipherlab.sh classic enigma "AAAAA" --key AAA --trace
printf 'abc' | ./cipherlab.sh hash
./cipherlab.sh password --length 24
```

Use a new folder for the following demo files. The CLI asks for passphrases interactively and refuses to overwrite an existing output.

```bash
printf 'Meet at noon' > demo.txt
./cipherlab.sh seal demo.txt demo.clab
./cipherlab.sh open demo.clab restored.txt
cmp demo.txt restored.txt

./cipherlab.sh keygen ed25519 alice
./cipherlab.sh sign alice.private.clab demo.txt demo.sig
./cipherlab.sh verify alice.public.pem demo.txt demo.sig

./cipherlab.sh keygen rsa bob
./cipherlab.sh rsa-encrypt bob.public.pem demo.txt message.b64
./cipherlab.sh rsa-decrypt bob.private.clab message.b64 recovered.txt
```

Generated 3072-bit RSA keys support messages up to 318 bytes. The browser handles UTF-8 text. The RSA CLI also preserves binary files. Use file encryption for larger inputs. Keep private keys and passphrases separate from the repository. Demo files may contain plaintext.

The classical tools accept up to 2,000 characters, or 4,000 when decrypting Playfair. Standard input uses UTF-8. Piped classical output preserves line endings. Signing and file encryption read up to 16 MiB. The CLI hash command streams larger files. Commands that request a passphrase require a terminal with hidden input.

## Development

The UI uses React, TypeScript, D3 and esbuild. FastAPI serves the bundled UI and the local JSON API. Python’s `cryptography` library implements modern encryption and signing. The CLI calls the same Python modules directly. No database server is required.

| Path | Purpose |
| --- | --- |
| `cipherlab/classic.py` | Historical transformations and step traces |
| `cipherlab/crypto.py` | Encryption, key import and export, signatures, hashes, randomness |
| `cipherlab/notes.py` | Local encrypted notebook |
| `cipherlab/server.py` | Loopback request validation and API |
| `cipherlab/__main__.py` | CLI and server startup |
| `ui/src/` | React components, visualizations and styles |
| `cipherlab/static/` | Prebuilt assets and third-party notices |
| `tests/` | Unit, HTTP and optional browser tests |

To rebuild the browser bundle, use Node.js 22 or newer and npm in the UI directory.

```bash
cd ui
npm ci
npm run build
cd ..
```

To run the standard tests, initialize the environment once, then run unittest.

```bash
bash cipherlab.sh --version
.venv/bin/python -m unittest discover -s tests -v
```

For optional browser checks, install Playwright in a separate environment. The test starts its own server on a temporary port, uses an isolated notebook and cleans up after itself.

```bash
python3 -m venv .venv-browser
.venv-browser/bin/python -m pip install playwright
.venv-browser/bin/python -m playwright install chromium firefox webkit
CHECK_LARGE_FILES=1 .venv-browser/bin/python tests/browser_smoke.py
BROWSER=firefox .venv-browser/bin/python tests/browser_smoke.py
BROWSER=webkit .venv-browser/bin/python tests/browser_smoke.py
```

The browser checks cover all ten screens, five viewport widths, key and file downloads, tamper rejection, search and theme controls. You can set `CHROMIUM_PATH`, `FIREFOX_PATH` or `WEBKIT_PATH` to select an executable. Set `AXE_PATH` to a local copy of `axe.min.js` to scan both themes.

See [security and file formats](SECURITY.md) and [third-party notices](cipherlab/static/notices.txt).
