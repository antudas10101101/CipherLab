"""One local SQLite notebook. Only ciphertext, row IDs and times go to disk."""

import os
import sqlite3
import stat
from contextlib import contextmanager
from pathlib import Path

from . import InputError
from .crypto import seal, unseal


class NotebookUnavailable(Exception):
    """A local database error. Filesystem details stay out of HTTP responses."""


def _database():
    directory = Path(os.environ.get("CIPHERLAB_HOME") or Path.home() / ".local/share/cipherlab")
    directory.mkdir(mode=0o700, parents=True, exist_ok=True)
    info = directory.lstat()
    if not stat.S_ISDIR(info.st_mode) or info.st_uid != os.getuid() or info.st_mode & 0o022:
        raise NotebookUnavailable
    path = directory / "notes.sqlite3"
    fd = os.open(path, os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW | os.O_NONBLOCK, 0o600)
    try:
        info = os.fstat(fd)
        if not stat.S_ISREG(info.st_mode) or info.st_uid != os.getuid() or info.st_nlink != 1:
            raise NotebookUnavailable
        if info.st_size and os.read(fd, 16) != b"SQLite format 3\x00":
            raise NotebookUnavailable
        # Also tighten permissions for databases created by earlier releases.
        if stat.S_IMODE(info.st_mode) != 0o600:
            os.fchmod(fd, 0o600)
    finally:
        os.close(fd)
    return sqlite3.connect(path)


@contextmanager
def connection():
    try:
        db = _database()
        try:
            with db:
                db.execute(
                    "CREATE TABLE IF NOT EXISTS notes (id INTEGER PRIMARY KEY AUTOINCREMENT, "
                    "created TEXT DEFAULT CURRENT_TIMESTAMP, content BLOB NOT NULL)"
                )
                yield db
        finally:
            db.close()
    except (OSError, sqlite3.Error) as exc:
        raise NotebookUnavailable from exc


def list_notes():
    with connection() as db:
        return [
            {"id": i, "created": t}
            for i, t in db.execute("SELECT id, created FROM notes ORDER BY id DESC")
        ]


def save(text: str, password: str):
    if not text.strip():
        raise InputError("Write a note first.")
    blob = seal(text.encode(), password)
    with connection() as db:
        return db.execute("INSERT INTO notes(content) VALUES (?)", (blob,)).lastrowid


def open_note(note_id: int, password: str, remove=False):
    with connection() as db:
        row = db.execute("SELECT content FROM notes WHERE id = ?", (note_id,)).fetchone()
        if row is None:
            raise InputError("Note not found.")
        if not isinstance(row[0], bytes):
            raise NotebookUnavailable
        result = unseal(row[0], password).decode()
        if remove:
            deleted = db.execute(
                "DELETE FROM notes WHERE id = ? AND content = ?", (note_id, row[0])
            )
            if deleted.rowcount != 1:
                raise InputError("Note changed. Reload and try again.")
            return ""
        return result
