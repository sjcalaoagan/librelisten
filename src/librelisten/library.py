"""SQLite-backed library. All writes belong to the application's GUI thread."""

from dataclasses import asdict
import json
from pathlib import Path
import sqlite3

from .documents import Book, Chapter


SCHEMA = """
CREATE TABLE books (
    id INTEGER PRIMARY KEY, revision TEXT NOT NULL UNIQUE, title TEXT NOT NULL,
    author TEXT NOT NULL, format TEXT NOT NULL, chapters TEXT NOT NULL, cover TEXT NOT NULL,
    notice TEXT NOT NULL, added TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%f','now')), opened TEXT,
    chapter INTEGER NOT NULL DEFAULT 0, sentence INTEGER NOT NULL DEFAULT 0,
    audio_chapter INTEGER NOT NULL DEFAULT 0, audio_sentence INTEGER NOT NULL DEFAULT 0,
    audio_ms INTEGER NOT NULL DEFAULT 0, finished INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE assets (
    book INTEGER NOT NULL REFERENCES books(id) ON DELETE CASCADE, digest TEXT NOT NULL,
    mime TEXT NOT NULL, content BLOB NOT NULL, PRIMARY KEY (book, digest)
);
CREATE TABLE bookmarks (
    book INTEGER NOT NULL REFERENCES books(id) ON DELETE CASCADE,
    chapter INTEGER NOT NULL, sentence INTEGER NOT NULL, PRIMARY KEY (book, chapter, sentence)
);
CREATE TABLE collections (name TEXT PRIMARY KEY COLLATE NOCASE);
CREATE TABLE memberships (
    book INTEGER NOT NULL REFERENCES books(id) ON DELETE CASCADE,
    collection TEXT NOT NULL REFERENCES collections(name) ON DELETE CASCADE,
    PRIMARY KEY (book, collection)
);
CREATE TABLE preferences (name TEXT PRIMARY KEY, value TEXT NOT NULL);
PRAGMA user_version = 1;
"""

AUDIO_DELETION_MIGRATION = """
CREATE TABLE pending_audio_deletions (revision TEXT PRIMARY KEY, chapters TEXT NOT NULL);
PRAGMA user_version = 2;
"""


class Library:
    def __init__(self, database: Path):
        database.parent.mkdir(parents=True, exist_ok=True)
        self.connection = sqlite3.connect(database)
        self.connection.row_factory = sqlite3.Row
        self.connection.execute("PRAGMA foreign_keys = ON")
        self.connection.execute("PRAGMA journal_mode = WAL")
        version = self.connection.execute("PRAGMA user_version").fetchone()[0]
        if version == 0:
            self.connection.executescript("BEGIN IMMEDIATE;\n" + SCHEMA + "\nCOMMIT;")
        if version < 2:
            self.connection.executescript("BEGIN IMMEDIATE;\n" + AUDIO_DELETION_MIGRATION + "\nCOMMIT;")

    def add(self, book: Book) -> int:
        with self.connection:
            previous = self.connection.execute("SELECT id FROM books WHERE revision=?", (book.revision,)).fetchone()
            if previous:
                return previous["id"]
            record = self.connection.execute(
                "INSERT INTO books(revision,title,author,format,chapters,cover,notice) VALUES(?,?,?,?,?,?,?)",
                (book.revision, book.title, book.author, book.format,
                 json.dumps([asdict(chapter) for chapter in book.chapters], ensure_ascii=False),
                 book.cover, book.notice),
            )
            self.connection.executemany("INSERT INTO assets VALUES(?,?,?,?)",
                                        [(record.lastrowid, key, mime, raw) for key, (mime, raw) in book.assets.items()])
            return record.lastrowid

    def open(self, book_id: int) -> tuple[dict, list[Chapter]]:
        with self.connection:
            row = self.connection.execute("SELECT * FROM books WHERE id=?", (book_id,)).fetchone()
            if row is None:
                raise ValueError("This book is no longer in your library.")
            self.connection.execute("UPDATE books SET opened=strftime('%Y-%m-%dT%H:%M:%f','now') WHERE id=?", (book_id,))
        details = dict(row)
        chapters = [Chapter(**item) for item in json.loads(details.pop("chapters"))]
        return details, chapters

    def entries(self) -> list[dict]:
        rows = self.connection.execute(
            """SELECT books.id, title, author, format, cover, added, COALESCE(opened, '') AS opened, finished,
                      chapter, sentence, notice, json_array_length(chapters) AS chapter_count,
                      COALESCE((SELECT sum(json_array_length(ch.value,'$.sentences')) FROM json_each(chapters) AS ch),0) AS size,
                      COALESCE((SELECT sum(json_array_length(ch.value,'$.sentences')) FROM json_each(chapters) AS ch
                                WHERE CAST(ch.key AS INTEGER)<books.chapter),0) AS prior
               FROM books ORDER BY opened DESC, added DESC, books.id DESC""",
        ).fetchall()
        memberships = {}
        for row in self.connection.execute("SELECT book,collection FROM memberships ORDER BY collection"):
            memberships.setdefault(row["book"], []).append(row["collection"])
        result = []
        for row in rows:
            book = dict(row)
            book["progress"] = 100 if book["finished"] else min(99, round(100 * (book["prior"] + book["sentence"]) / max(1, book["size"])))
            book["collections"] = memberships.get(book["id"], [])
            result.append(book)
        return result

    def asset(self, book_id: int, digest: str):
        return self.connection.execute(
            "SELECT mime,content FROM assets WHERE book=? AND digest=?", (book_id, digest)
        ).fetchone()

    def progress(self, book_id: int, chapter: int, sentence: int, audio: int | None = None):
        with self.connection:
            if audio is not None:
                self.connection.execute(
                    "UPDATE books SET chapter=?,sentence=?,audio_chapter=?,audio_sentence=?,audio_ms=? WHERE id=?",
                    (chapter, sentence, chapter, sentence, audio, book_id),
                )
            else:
                self.connection.execute("UPDATE books SET chapter=?,sentence=? WHERE id=?", (chapter, sentence, book_id))

    def audio_progress(self, book_id: int, chapter: int, sentence: int, offset: int):
        with self.connection:
            self.connection.execute(
                "UPDATE books SET audio_chapter=?,audio_sentence=?,audio_ms=? WHERE id=?",
                (chapter, sentence, offset, book_id),
            )

    def finish(self, book_id: int, finished: bool = True):
        with self.connection:
            self.connection.execute("UPDATE books SET finished=? WHERE id=?", (finished, book_id))

    def edit(self, book_id: int, title: str, author: str, collections: list[str]):
        if not title.strip() or len(title) > 200 or len(author) > 200:
            raise ValueError("Enter a title, and keep the title and author under 200 characters.")
        cleaned = {name.strip() for name in collections if name.strip()}
        if any(len(name) > 80 for name in cleaned):
            raise ValueError("Use collection names of 80 characters or fewer.")
        with self.connection:
            self.connection.execute("UPDATE books SET title=?,author=? WHERE id=?", (title.strip(), author.strip(), book_id))
            self.connection.execute("DELETE FROM memberships WHERE book=?", (book_id,))
            for name in cleaned:
                self.connection.execute("INSERT OR IGNORE INTO collections VALUES(?)", (name,))
                self.connection.execute(
                    "INSERT OR IGNORE INTO memberships SELECT ?,name FROM collections WHERE name=?", (book_id, name),
                )

    def collections(self) -> list[str]:
        return [row["name"] for row in self.connection.execute("SELECT name FROM collections ORDER BY name")]

    def create_collection(self, name: str):
        name = name.strip()
        if not name or len(name) > 80 or "," in name:
            raise ValueError("Use a collection name of 1 to 80 characters without commas.")
        with self.connection:
            self.connection.execute("INSERT OR IGNORE INTO collections VALUES(?)", (name,))

    def delete(self, book_id: int):
        with self.connection:
            removed = self.connection.execute(
                "DELETE FROM books WHERE id=? RETURNING revision,chapters", (book_id,),
            ).fetchone()
            if removed:
                self.connection.execute("INSERT OR IGNORE INTO pending_audio_deletions VALUES (?,?)", tuple(removed))
            return removed

    def pending_audio_deletions(self):
        return self.connection.execute("SELECT revision,chapters FROM pending_audio_deletions").fetchall()

    def finish_audio_deletion(self, revision: str):
        with self.connection:
            self.connection.execute("DELETE FROM pending_audio_deletions WHERE revision=?", (revision,))

    def toggle_bookmark(self, book_id: int, chapter: int, sentence: int):
        coordinates = (book_id, chapter, sentence)
        with self.connection:
            deleted = self.connection.execute("DELETE FROM bookmarks WHERE book=? AND chapter=? AND sentence=?", coordinates)
            if deleted.rowcount == 0:
                self.connection.execute("INSERT INTO bookmarks VALUES(?,?,?)", coordinates)

    def bookmarks(self, book_id: int) -> list[dict]:
        return [dict(row) for row in self.connection.execute(
            "SELECT chapter,sentence FROM bookmarks WHERE book=? ORDER BY chapter,sentence", (book_id,),
        )]

    def get_settings(self):
        return {row["name"]: json.loads(row["value"]) for row in self.connection.execute("SELECT * FROM preferences")}

    def set_setting(self, name: str, value):
        self.set_settings({name: value})

    def set_settings(self, values: dict):
        with self.connection:
            self.connection.executemany(
                "INSERT INTO preferences VALUES(?,?) ON CONFLICT(name) DO UPDATE SET value=excluded.value",
                [(name, json.dumps(value)) for name, value in values.items()],
            )
