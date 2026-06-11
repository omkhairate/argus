import json
import sqlite3
from datetime import datetime
from pathlib import Path

import numpy as np

from argus.models import MemoryRecord, SearchHit


class MemoryStore:
    def __init__(self, db_path: Path):
        self.db_path = db_path
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_db()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        return conn

    def _init_db(self) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS memories (
                    id TEXT PRIMARY KEY,
                    captured_at TEXT NOT NULL,
                    image_path TEXT,
                    caption TEXT NOT NULL,
                    source TEXT NOT NULL,
                    metadata_json TEXT NOT NULL,
                    embedding_json TEXT NOT NULL
                )
                """
            )
            conn.execute("CREATE INDEX IF NOT EXISTS idx_memories_captured_at ON memories(captured_at)")

    def add(self, record: MemoryRecord, embedding: list[float]) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                INSERT OR REPLACE INTO memories
                    (id, captured_at, image_path, caption, source, metadata_json, embedding_json)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    record.id,
                    record.captured_at.isoformat(),
                    str(record.image_path) if record.image_path else None,
                    record.caption,
                    record.source,
                    json.dumps(record.metadata, sort_keys=True),
                    json.dumps(embedding),
                ),
            )

    def recent(self, limit: int = 20) -> list[MemoryRecord]:
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT * FROM memories ORDER BY captured_at DESC LIMIT ?",
                (limit,),
            ).fetchall()
        return [self._row_to_record(row) for row in rows]

    def get(self, memory_id: str) -> MemoryRecord | None:
        with self._connect() as conn:
            row = conn.execute("SELECT * FROM memories WHERE id = ?", (memory_id,)).fetchone()
        return self._row_to_record(row) if row else None

    def search(self, query_embedding: list[float], limit: int = 8) -> list[SearchHit]:
        query = np.array(query_embedding, dtype=np.float32)
        query_norm = float(np.linalg.norm(query))
        if query_norm:
            query = query / query_norm

        hits: list[SearchHit] = []
        with self._connect() as conn:
            rows = conn.execute("SELECT * FROM memories").fetchall()

        for row in rows:
            embedding = np.array(json.loads(row["embedding_json"]), dtype=np.float32)
            score = cosine_similarity(query, embedding)
            hits.append(SearchHit(record=self._row_to_record(row), score=score))

        return sorted(hits, key=lambda hit: hit.score, reverse=True)[:limit]

    @staticmethod
    def _row_to_record(row: sqlite3.Row) -> MemoryRecord:
        return MemoryRecord(
            id=row["id"],
            captured_at=datetime.fromisoformat(row["captured_at"]),
            image_path=Path(row["image_path"]) if row["image_path"] else None,
            caption=row["caption"],
            source=row["source"],
            metadata=json.loads(row["metadata_json"]),
        )


def cosine_similarity(left: np.ndarray, right: np.ndarray) -> float:
    left_norm = float(np.linalg.norm(left))
    right_norm = float(np.linalg.norm(right))
    if not left_norm or not right_norm:
        return 0.0
    return float(np.dot(left, right) / (left_norm * right_norm))
