from __future__ import annotations

import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator

from .chunking import Chunk
from .retrieval import ChunkRecord, tokenize

SCHEMA = """
CREATE TABLE IF NOT EXISTS documents (
    id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    extension TEXT NOT NULL,
    size INTEGER NOT NULL,
    created_at TEXT NOT NULL,
    chunk_count INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE IF NOT EXISTS chunks (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    document_id TEXT NOT NULL REFERENCES documents(id) ON DELETE CASCADE,
    chunk_index INTEGER NOT NULL,
    page INTEGER,
    text TEXT NOT NULL,
    tokens TEXT NOT NULL,
    char_count INTEGER NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_chunks_document_id ON chunks(document_id);
"""


class Database:
    def __init__(self, path: Path):
        self.path = path

    @contextmanager
    def connect(self) -> Iterator[sqlite3.Connection]:
        connection = sqlite3.connect(self.path, timeout=30)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys = ON")
        try:
            yield connection
            connection.commit()
        except Exception:
            connection.rollback()
            raise
        finally:
            connection.close()

    def init(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.connect() as connection:
            connection.executescript(SCHEMA)

    def add_document(
        self,
        *,
        document_id: str,
        name: str,
        extension: str,
        size: int,
        created_at: str,
        chunks: list[Chunk],
    ) -> None:
        rows = [
            (
                document_id,
                chunk.index,
                chunk.page,
                chunk.text,
                " ".join(tokenize(chunk.text)),
                len(chunk.text),
            )
            for chunk in chunks
        ]
        with self.connect() as connection:
            connection.execute(
                """
                INSERT INTO documents (id, name, extension, size, created_at, chunk_count)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (document_id, name, extension, size, created_at, len(chunks)),
            )
            connection.executemany(
                """
                INSERT INTO chunks
                    (document_id, chunk_index, page, text, tokens, char_count)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                rows,
            )

    def list_documents(self) -> list[dict]:
        with self.connect() as connection:
            rows = connection.execute(
                """
                SELECT id, name, extension, size, created_at, chunk_count
                FROM documents
                ORDER BY created_at DESC
                """
            ).fetchall()
        return [dict(row) for row in rows]

    def document_exists(self, name: str) -> bool:
        with self.connect() as connection:
            row = connection.execute(
                "SELECT 1 FROM documents WHERE name = ? LIMIT 1", (name,)
            ).fetchone()
        return row is not None

    def get_document(self, document_id: str) -> dict | None:
        with self.connect() as connection:
            row = connection.execute(
                """
                SELECT id, name, extension, size, created_at, chunk_count
                FROM documents
                WHERE id = ?
                """,
                (document_id,),
            ).fetchone()
        return dict(row) if row else None

    def delete_document(self, document_id: str) -> bool:
        with self.connect() as connection:
            cursor = connection.execute(
                "DELETE FROM documents WHERE id = ?", (document_id,)
            )
            return cursor.rowcount > 0

    def all_chunks(self) -> list[ChunkRecord]:
        with self.connect() as connection:
            rows = connection.execute(
                """
                SELECT
                    c.id,
                    c.document_id,
                    d.name AS document_name,
                    c.page,
                    c.chunk_index,
                    c.text,
                    c.tokens
                FROM chunks c
                JOIN documents d ON d.id = c.document_id
                ORDER BY c.id
                """
            ).fetchall()
        return [
            ChunkRecord(
                id=row["id"],
                document_id=row["document_id"],
                document_name=row["document_name"],
                page=row["page"],
                chunk_index=row["chunk_index"],
                text=row["text"],
                tokens=row["tokens"],
            )
            for row in rows
        ]

    def stats(self) -> dict:
        with self.connect() as connection:
            row = connection.execute(
                """
                SELECT
                    (SELECT COUNT(*) FROM documents) AS documents,
                    (SELECT COUNT(*) FROM chunks) AS chunks
                """
            ).fetchone()
        return {"documents": row["documents"], "chunks": row["chunks"]}