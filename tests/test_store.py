from datetime import datetime, timezone

from argus.cleo_client import CleoArgusClient
from argus.models import GraphEdge, GraphNode, MemoryRecord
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


def test_store_privacy_delete_and_graph(tmp_path):
    store = MemoryStore(tmp_path / "memory.sqlite3")
    first = MemoryRecord(
        id="first",
        captured_at=datetime(2026, 6, 11, 9, 0, tzinfo=timezone.utc),
        caption="morning desk",
    )
    second = MemoryRecord(
        id="second",
        captured_at=datetime(2026, 6, 11, 11, 0, tzinfo=timezone.utc),
        caption="lab meeting",
    )
    store.add(first, [1.0, 0.0])
    store.add(second, [0.0, 1.0])

    store.set_capture_enabled(False, "private space")
    assert store.capture_enabled() is False
    assert store.get_setting("capture_reason") == "private space"

    store.upsert_graph_node(GraphNode(id="person:cleo", label="Cleo", type="assistant"))
    store.upsert_graph_node(GraphNode(id="place:lab", label="Lab", type="place"))
    store.upsert_graph_edge(
        GraphEdge(
            id="edge:cleo-lab",
            source_id="person:cleo",
            target_id="place:lab",
            relation="visited",
            evidence_memory_id="second",
        )
    )
    nodes, edges = store.graph()
    assert [node.id for node in nodes] == ["person:cleo", "place:lab"]
    assert edges[0].relation == "visited"

    deleted = store.delete_between(
        datetime(2026, 6, 11, 8, 0, tzinfo=timezone.utc),
        datetime(2026, 6, 11, 10, 0, tzinfo=timezone.utc),
    )

    assert deleted == 1
    assert store.get("first") is None
    assert store.get("second") is not None


def test_pipeline_summarizes_day(tmp_path):
    pipeline = MemoryPipeline(
        settings=SettingsStub(tmp_path / "images"),
        store=MemoryStore(tmp_path / "memory.sqlite3"),
        captions=StaticCaptionProvider(),
        embeddings=KeywordEmbeddingProvider(),
        answers=EchoAnswerProvider(),
    )
    pipeline.add_text_event(
        "desk with notebook and red mug",
        source="note",
        happened_at=datetime(2026, 6, 11, 9, 0),
    )

    result = pipeline.summarize_day(datetime(2026, 6, 11).date())

    assert result.date == "2026-06-11"
    assert "Summarize this day" in result.summary
    assert "red mug" in result.summary
