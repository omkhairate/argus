from datetime import datetime, timezone

from argus.cleo_client import CleoArgusClient
from argus.models import MemoryRecord
from argus.pipeline import MemoryPipeline
from argus.store import MemoryStore


def test_search_returns_best_caption_match(tmp_path):
    store = MemoryStore(tmp_path / "memory.sqlite3")
    first = MemoryRecord(
        id="1",
        captured_at=datetime.now(timezone.utc),
        caption="coffee shop table with laptop and charger",
    )
    second = MemoryRecord(
        id="2",
        captured_at=datetime.now(timezone.utc),
        caption="outdoor street and trees",
    )
    store.add(first, [1.0, 0.0])
    store.add(second, [0.0, 1.0])

    hits = store.search([1.0, 0.0], limit=1)

    assert hits[0].record.id == "1"


class StaticCaptionProvider:
    def caption_image(self, image_path):
        return "desk with notebook, keys, and a red mug"


class KeywordEmbeddingProvider:
    def embed(self, text: str):
        lowered = text.lower()
        return [
            1.0 if "desk" in lowered else 0.0,
            1.0 if "mug" in lowered else 0.0,
            1.0 if "meeting" in lowered else 0.0,
        ]


class EchoAnswerProvider:
    def answer(self, question: str, context: str):
        return f"{question} :: {context}"


class SettingsStub:
    def __init__(self, image_dir):
        self.image_dir = image_dir


def test_pipeline_answer_includes_retrieved_context(tmp_path):
    store = MemoryStore(tmp_path / "memory.sqlite3")
    pipeline = MemoryPipeline(
        settings=SettingsStub(tmp_path / "images"),
        store=store,
        captions=StaticCaptionProvider(),
        embeddings=KeywordEmbeddingProvider(),
        answers=EchoAnswerProvider(),
    )
    pipeline.add_text_event("desk with notebook and red mug", source="note")

    result = pipeline.answer("what was on my desk?", limit=1)

    assert "what was on my desk?" in result.answer
    assert "red mug" in result.answer
    assert result.hits[0].record.source == "note"


def test_cleo_argus_client_shapes_query_request(monkeypatch):
    calls = []

    class Response:
        def raise_for_status(self):
            return None

        def json(self):
            return {"answer": "found it"}

    def fake_post(url, json, timeout):
        calls.append((url, json, timeout))
        return Response()

    monkeypatch.setattr("argus.cleo_client.requests.post", fake_post)

    client = CleoArgusClient("http://cleo.local:8000", timeout=3)
    result = client.query_memory("where are my keys?", limit=4)

    assert result["answer"] == "found it"
    assert calls == [
        (
            "http://cleo.local:8000/addon/query",
            {"query": "where are my keys?", "limit": 4},
            3,
        )
    ]
