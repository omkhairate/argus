import json
import sqlite3
from datetime import datetime
from pathlib import Path

import numpy as np

from argus.models import GraphEdge, GraphNode, MemoryRecord, SearchHit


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
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS settings (
                    key TEXT PRIMARY KEY,
                    value TEXT NOT NULL
                )
                """
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS graph_nodes (
                    id TEXT PRIMARY KEY,
                    label TEXT NOT NULL,
                    type TEXT NOT NULL,
                    metadata_json TEXT NOT NULL
                )
                """
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS graph_edges (
                    id TEXT PRIMARY KEY,
                    source_id TEXT NOT NULL,
                    target_id TEXT NOT NULL,
                    relation TEXT NOT NULL,
                    evidence_memory_id TEXT,
                    metadata_json TEXT NOT NULL,
                    FOREIGN KEY(source_id) REFERENCES graph_nodes(id),
                    FOREIGN KEY(target_id) REFERENCES graph_nodes(id)
                )
                """
            )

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

    def between(self, start: datetime, end: datetime) -> list[MemoryRecord]:
        with self._connect() as conn:
            rows = conn.execute(
                """
                SELECT * FROM memories
                WHERE captured_at >= ? AND captured_at < ?
                ORDER BY captured_at ASC
                """,
                (start.isoformat(), end.isoformat()),
            ).fetchall()
        return [self._row_to_record(row) for row in rows]

    def delete_between(self, start: datetime, end: datetime) -> int:
        with self._connect() as conn:
            rows = conn.execute(
                """
                SELECT image_path FROM memories
                WHERE captured_at >= ? AND captured_at < ?
                """,
                (start.isoformat(), end.isoformat()),
            ).fetchall()
            result = conn.execute(
                """
                DELETE FROM memories
                WHERE captured_at >= ? AND captured_at < ?
                """,
                (start.isoformat(), end.isoformat()),
            )
        for row in rows:
            if row["image_path"]:
                Path(row["image_path"]).unlink(missing_ok=True)
        return int(result.rowcount or 0)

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

    def capture_enabled(self) -> bool:
        return self.get_setting("capture_enabled", "true") == "true"

    def set_capture_enabled(self, enabled: bool, reason: str | None = None) -> None:
        self.set_setting("capture_enabled", "true" if enabled else "false")
        if reason:
            self.set_setting("capture_reason", reason)

    def get_setting(self, key: str, default: str = "") -> str:
        with self._connect() as conn:
            row = conn.execute("SELECT value FROM settings WHERE key = ?", (key,)).fetchone()
        return row["value"] if row else default

    def set_setting(self, key: str, value: str) -> None:
        with self._connect() as conn:
            conn.execute(
                "INSERT OR REPLACE INTO settings (key, value) VALUES (?, ?)",
                (key, value),
            )

    def upsert_graph_node(self, node: GraphNode) -> GraphNode:
        with self._connect() as conn:
            conn.execute(
                """
                INSERT OR REPLACE INTO graph_nodes (id, label, type, metadata_json)
                VALUES (?, ?, ?, ?)
                """,
                (node.id, node.label, node.type, json.dumps(node.metadata, sort_keys=True)),
            )
        return node

    def upsert_graph_edge(self, edge: GraphEdge) -> GraphEdge:
        with self._connect() as conn:
            conn.execute(
                """
                INSERT OR REPLACE INTO graph_edges
                    (id, source_id, target_id, relation, evidence_memory_id, metadata_json)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (
                    edge.id,
                    edge.source_id,
                    edge.target_id,
                    edge.relation,
                    edge.evidence_memory_id,
                    json.dumps(edge.metadata, sort_keys=True),
                ),
            )
        return edge

    def graph(self) -> tuple[list[GraphNode], list[GraphEdge]]:
        with self._connect() as conn:
            node_rows = conn.execute("SELECT * FROM graph_nodes ORDER BY label").fetchall()
            edge_rows = conn.execute("SELECT * FROM graph_edges ORDER BY relation").fetchall()
        return (
            [self._row_to_graph_node(row) for row in node_rows],
            [self._row_to_graph_edge(row) for row in edge_rows],
        )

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

    @staticmethod
    def _row_to_graph_node(row: sqlite3.Row) -> GraphNode:
        return GraphNode(
            id=row["id"],
            label=row["label"],
            type=row["type"],
            metadata=json.loads(row["metadata_json"]),
        )

    @staticmethod
    def _row_to_graph_edge(row: sqlite3.Row) -> GraphEdge:
        return GraphEdge(
            id=row["id"],
            source_id=row["source_id"],
            target_id=row["target_id"],
            relation=row["relation"],
            evidence_memory_id=row["evidence_memory_id"],
            metadata=json.loads(row["metadata_json"]),
        )


def cosine_similarity(left: np.ndarray, right: np.ndarray) -> float:
    left_norm = float(np.linalg.norm(left))
    right_norm = float(np.linalg.norm(right))
    if not left_norm or not right_norm:
        return 0.0
    return float(np.dot(left, right) / (left_norm * right_norm))
