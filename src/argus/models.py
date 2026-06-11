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
