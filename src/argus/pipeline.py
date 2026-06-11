import shutil
import uuid
from datetime import date, datetime, time, timezone
from pathlib import Path

from argus.config import Settings
from argus.models import AnswerResult, MemoryRecord, SearchHit, SummaryResult
from argus.providers import AnswerProvider, CaptionProvider, EmbeddingProvider
from argus.store import MemoryStore


class MemoryPipeline:
    def __init__(
        self,
        settings: Settings,
        store: MemoryStore,
        captions: CaptionProvider,
        embeddings: EmbeddingProvider,
        answers: AnswerProvider,
    ):
        self.settings = settings
        self.store = store
        self.captions = captions
        self.embeddings = embeddings
        self.answers = answers

    def ingest_image(
        self,
        image_path: Path,
        captured_at: datetime | None = None,
        metadata: dict[str, str] | None = None,
    ) -> MemoryRecord:
        captured_at = captured_at or datetime.now(timezone.utc)
        memory_id = uuid.uuid4().hex
        stored_path = self._copy_image(image_path, memory_id)
        caption = self.captions.caption_image(stored_path)
        record = MemoryRecord(
            id=memory_id,
            captured_at=captured_at,
            image_path=stored_path,
            caption=caption,
            source="camera",
            metadata=metadata or {},
        )
        searchable_text = self._searchable_text(record)
        self.store.add(record, self.embeddings.embed(searchable_text))
        return record

    def add_text_event(
        self,
        text: str,
        source: str,
        happened_at: datetime | None = None,
        metadata: dict[str, str] | None = None,
    ) -> MemoryRecord:
        record = MemoryRecord(
            id=uuid.uuid4().hex,
            captured_at=happened_at or datetime.now(timezone.utc),
            image_path=None,
            caption=text,
            source=source,
            metadata=metadata or {},
        )
        self.store.add(record, self.embeddings.embed(self._searchable_text(record)))
        return record

    def search(self, query: str, limit: int = 8) -> list[SearchHit]:
        return self.store.search(self.embeddings.embed(query), limit=limit)

    def answer(self, question: str, limit: int = 8) -> AnswerResult:
        hits = self.search(question, limit=limit)
        context = self._hits_context(hits)
        return AnswerResult(
            question=question,
            answer=self.answers.answer(question, context),
            hits=hits,
        )

    def summarize_day(self, day: date) -> SummaryResult:
        start = datetime.combine(day, time.min)
        end = datetime.combine(day, time.max)
        records = self.store.between(start, end)
        context = self._records_context(records)
        prompt = (
            f"Summarize this day ({day.isoformat()}) from Argus memories. "
            "Group by rough time of day, mention useful follow-ups, and stay factual."
        )
        summary = self.answers.answer(prompt, context)
        return SummaryResult(date=day.isoformat(), summary=summary, records=records)

    def _copy_image(self, image_path: Path, memory_id: str) -> Path:
        suffix = image_path.suffix.lower() or ".jpg"
        destination = self.settings.image_dir / f"{memory_id}{suffix}"
        shutil.copy2(image_path, destination)
        return destination

    @staticmethod
    def _searchable_text(record: MemoryRecord) -> str:
        metadata = " ".join(f"{key}: {value}" for key, value in sorted(record.metadata.items()))
        return (
            f"time: {record.captured_at.isoformat()}\n"
            f"source: {record.source}\n"
            f"caption: {record.caption}\n"
            f"metadata: {metadata}"
        )

    @staticmethod
    def _hits_context(hits: list[SearchHit]) -> str:
        lines = []
        for index, hit in enumerate(hits, start=1):
            record = hit.record
            metadata = ", ".join(f"{key}={value}" for key, value in sorted(record.metadata.items()))
            lines.append(
                f"{index}. time={record.captured_at.isoformat()} "
                f"source={record.source} score={hit.score:.3f} metadata=[{metadata}]\n"
                f"   {record.caption}"
            )
        return "\n".join(lines)

    @staticmethod
    def _records_context(records: list[MemoryRecord]) -> str:
        lines = []
        for index, record in enumerate(records, start=1):
            metadata = ", ".join(f"{key}={value}" for key, value in sorted(record.metadata.items()))
            lines.append(
                f"{index}. time={record.captured_at.isoformat()} "
                f"source={record.source} metadata=[{metadata}]\n"
                f"   {record.caption}"
            )
        return "\n".join(lines)
