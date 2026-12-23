"""One local SQLite notebook. Only ciphertext, row IDs and times go to disk."""

import os
import sqlite3
from contextlib import contextmanager
from pathlib import Path

from .crypto import seal, unseal


@contextmanager
def connection():
    directory = Path(os.environ.get("CIPHERLAB_HOME") or Path.home() / ".local/share/cipherlab")
    directory.mkdir(mode=0o700, parents=True, exist_ok=True)
    db = sqlite3.connect(directory / "notes.sqlite3")
    try:
        with db:
            db.execute(
                "CREATE TABLE IF NOT EXISTS notes (id INTEGER PRIMARY KEY AUTOINCREMENT, "
                "created TEXT DEFAULT CURRENT_TIMESTAMP, content BLOB NOT NULL)"
            )
            yield db
    finally:
        db.close()


def list_notes():
    with connection() as db:
        return [
            {"id": i, "created": t}
            for i, t in db.execute("SELECT id, created FROM notes ORDER BY id DESC")
        ]


def save(text: str, password: str):
    if not text.strip():
        raise ValueError("Write a note first.")
    blob = seal(text.encode(), password)
    with connection() as db:
        return db.execute("INSERT INTO notes(content) VALUES (?)", (blob,)).lastrowid


def open_note(note_id: int, password: str, remove=False):
    with connection() as db:
        row = db.execute("SELECT content FROM notes WHERE id = ?", (note_id,)).fetchone()
        if row is None:
            raise ValueError("Note not found.")
        result = unseal(row[0], password).decode()
        if remove:
            db.execute("DELETE FROM notes WHERE id = ?", (note_id,))
            return ""
        return result
