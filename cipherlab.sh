#!/usr/bin/env bash
# Install locally on first use. Never install packages into the system Python.
set -euo pipefail
root="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
py="$root/.venv/bin/python"
if [[ ! -x "$py" ]]; then
    python3 -c 'import sys; sys.exit(0 if sys.version_info >= (3, 11) else "CipherLab needs Python 3.11 or newer.")'
    if ! python3 -m venv "$root/.venv"; then
        printf '%s\n' 'On Linux Mint, install python3-venv and run the launcher again.' >&2
        exit 1
    fi
fi
if [[ ! -f "$root/.venv/.cipherlab-ready" || "$root/requirements.txt" -nt "$root/.venv/.cipherlab-ready" ]]; then
    "$py" -m pip install --disable-pip-version-check --requirement "$root/requirements.txt" >&2
    touch "$root/.venv/.cipherlab-ready"
fi
if [[ $# -eq 0 ]]; then set -- serve; fi
# Resolve user-supplied filenames from the calling directory.
export PYTHONPATH="$root"
exec "$py" -P -m cipherlab "$@"
