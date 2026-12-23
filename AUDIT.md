# CipherLab 1.0.1 test and security review

Reviewed on 23 December 2026 against [the original release](https://github.com/antudas10101101/CipherLab/commit/a260be17afbc6ad4026807fdf7a8570e03062ae6). The review used temporary notebooks, generated test keys and synthetic files on Linux.

## What changed

| Finding | Change and verification |
| --- | --- |
| A terminal without hidden input could fall back to echoing a passphrase. | The CLI stops if secure prompting is unavailable. A terminal test checked echo during entry and confirmation. A detached process refused input and created no file. |
| The default notebook directory was private, but the database could inherit mode `0644` in a readable custom directory. | The app restricts its database to `0600` on access, checks ownership and rejects shared writable directories and linked database files. A test reopened an older database and checked its permissions. |
| The public key editor could export pasted text verbatim or diverge from a loaded private key. | Public downloads are generated from a validated public key. The public field is read-only while a private key is loaded. Tests cover malformed keys, private PEM, encrypted backups and key changes. |
| Revealed passphrases could stay visible across operations. Open notes stayed visible until manually locked. | Passphrase fields reset to masked mode. Open notes lock on page hide, when the tab is hidden or after five minutes. Hidden tabs cannot reopen a note when a pending request completes. |
| Early HTTP rejections missed response headers and some invalid inputs were silently converted. | The local API applies no-store, framing and content policies to rejections, validates field types and request sizes, and returns generic errors for internal failures. |
| Python installs used version ranges and did not verify package hashes. | The launcher checks a pinned lock and requires matching hashes on downloaded wheels. The UI continues to use its npm lock. |
| Piped cipher output gained extra line breaks. RSA accepted binary files that its CLI could not restore. | Tests compare the original bytes with the recovered output, including Unicode, CRLF, null bytes and non-UTF-8 data. CLI file reads have explicit limits, except streaming hashes. |
| Some controls had low contrast or mismatched accessible names. Certain pasted values could be cut short. | Adjusted both themes and control names. Oversized messages, notes and passphrases now produce errors so users can correct the input. |

## Verification

| Check | Result |
| --- | --- |
| Python unit, CLI and loopback HTTP suite | 53 tests passed. The Python coverage run measured 98% combined statement and branch coverage. |
| Installation and upgrade | Verified the launcher on Python 3.11, 3.12 and 3.13, a second launch without an index, and opening an existing file, encrypted note and encrypted signing key after upgrading. |
| Browser workflows | Headless Chromium, Firefox and WebKit. Each run checked all ten screens at 320, 390, 768, 1024 and 1440 pixels. |
| Browser operations | Checked key backups, signatures, checksum comparison, wrong passphrases, changed ciphertext, note locking and deletion, six challenges, three badges, saved preferences, search and all benchmark sizes. |
| File limits | The API and Chromium restored a 16 MiB binary file byte for byte and rejected a file one byte over the limit. |
| Accessibility | axe-core 4.14.1 scanned ten screens in both themes in Chromium using WCAG 2.0 and 2.1 A/AA tags. No automated violations remained. |
| Dependencies | pip-audit checked 17 locked Python packages. npm audit reported 52 dependencies. Neither reported a known vulnerability on the review date. |
| Source and build | Bandit, ShellCheck, Ruff, TypeScript and Prettier passed. The production assets matched a clean build from the npm lock. |
| Secret detection | Reviewed scanner findings in source and the generated bundle. They were historical rotor data, expected digests, test values, a PEM marker and a type check on a password field. No live credentials were identified. |

## Repeat the checks

Follow the [development instructions](README.md#development) for the application, Python tests and browser checks. Run the following from the repository root with review tools installed in a separate environment.

```bash
pip-audit --disable-pip --require-hashes -r requirements.lock
bandit -rq cipherlab
shellcheck cipherlab.sh
ruff check cipherlab tests
detect-secrets scan --no-verify
(cd ui && npm ci && npm run build && npm audit)
git diff --exit-code -- cipherlab/static
```

For the optional accessibility pass, install axe-core in a temporary directory and pass the script path to the Chromium test.

```bash
tools_dir=$(mktemp -d)
npm install --prefix "$tools_dir" --no-audit --no-fund axe-core@4.14.1
AXE_PATH="$tools_dir/node_modules/axe-core/axe.min.js" CHECK_LARGE_FILES=1 \
  .venv-browser/bin/python tests/browser_smoke.py
```

## Remaining limits

This is a local engineering review. It does not certify the cryptography, establish complete accessibility conformance or cover every browser, device and operating system. Dependency advisories change. The service assumes a trusted computer and browser, uses loopback HTTP and has no separate user authentication. Other local processes can make requests. Extensions, clipboard history, downloads and memory can retain sensitive data. Use sample data and read the [security notes](SECURITY.md) before use.

The review followed the [Python guidance on password input](https://docs.python.org/3/library/getpass.html), [pip secure installs](https://pip.pypa.io/en/stable/topics/secure-installs/) and [OWASP REST security guidance](https://cheatsheetseries.owasp.org/cheatsheets/REST_Security_Cheat_Sheet.html).
