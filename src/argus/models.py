from datetime import datetime
from pathlib import Path

from pydantic import BaseModel, Field


class MemoryRecord(BaseModel):
    id: str
    captured_at: datetime
    image_path: Path | None = None
    caption: str
    source: str = "camera"
    metadata: dict[str, str] = Field(default_factory=dict)


class SearchHit(BaseModel):
    record: MemoryRecord
    score: float


class AnswerResult(BaseModel):
    question: str
    answer: str
    hits: list[SearchHit]


class SummaryResult(BaseModel):
    date: str
    summary: str
    records: list[MemoryRecord]


class GraphNode(BaseModel):
    id: str
    label: str
    type: str = "entity"
    metadata: dict[str, str] = Field(default_factory=dict)


class GraphEdge(BaseModel):
    id: str
    source_id: str
    target_id: str
    relation: str
    evidence_memory_id: str | None = None
    metadata: dict[str, str] = Field(default_factory=dict)
