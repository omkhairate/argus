import tempfile
from datetime import date, datetime
from pathlib import Path

from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from argus.app_factory import get_pipeline
from argus.config import get_settings
from argus.models import GraphEdge, GraphNode

app = FastAPI(title="Argus")
static_dir = Path(__file__).resolve().parent / "web"
app.mount("/static", StaticFiles(directory=static_dir), name="static")


class AddonQuery(BaseModel):
    query: str
    limit: int = 8


class AddonContext(BaseModel):
    text: str
    source: str = "cleo"
    happened_at: str | None = None
    metadata: dict[str, str] = Field(default_factory=dict)


class CaptureStateUpdate(BaseModel):
    enabled: bool
    reason: str | None = None


@app.get("/")
def index():
    return FileResponse(static_dir / "index.html")


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/addon/manifest")
def addon_manifest():
    return {
        "id": "argus",
        "name": "Argus",
        "description": "Local episodic memory add-on for wearable images, calendar, mail, and timeline search.",
        "version": "0.1.0",
        "local_first": True,
        "capabilities": [
            "episodic_memory_search",
            "wearable_camera_ingest",
            "memory_question_answering",
            "calendar_context_import",
            "mail_context_import",
            "cleo_context_ingest",
            "day_summary",
            "privacy_controls",
            "knowledge_graph_sync",
        ],
        "tools": [
            {
                "name": "argus.query_memory",
                "method": "POST",
                "path": "/addon/query",
                "description": "Ask Argus a natural-language question about stored memories.",
                "input_schema": {
                    "type": "object",
                    "properties": {
                        "query": {"type": "string"},
                        "limit": {"type": "integer", "default": 8},
                    },
                    "required": ["query"],
                },
            },
            {
                "name": "argus.ingest_context",
                "method": "POST",
                "path": "/addon/context",
                "description": "Store Cleo context, notes, or conversation events in Argus memory.",
            },
            {
                "name": "argus.summarize_day",
                "method": "GET",
                "path": "/addon/summary",
                "description": "Summarize one day from Argus timeline records.",
            },
            {
                "name": "argus.sync_graph",
                "method": "GET",
                "path": "/graph",
                "description": "Read Argus knowledge graph nodes and relationships.",
            },
            {
                "name": "argus.recent_memories",
                "method": "GET",
                "path": "/memories/recent",
                "description": "Return recent memory records from the Argus timeline.",
            },
            {
                "name": "argus.ingest_image",
                "method": "POST",
                "path": "/memories/images",
                "description": "Upload a wearable camera image with timestamp metadata.",
            },
        ],
    }


@app.post("/addon/context")
def addon_context(payload: AddonContext):
    happened_at = datetime.fromisoformat(payload.happened_at) if payload.happened_at else None
    record = get_pipeline().add_text_event(
        payload.text,
        payload.source,
        happened_at=happened_at,
        metadata=payload.metadata,
    )
    return record.model_dump(mode="json")


@app.post("/addon/query")
def addon_query(payload: AddonQuery):
    result = get_pipeline().answer(payload.query, limit=payload.limit)
    return {
        "addon": "argus",
        "query": result.question,
        "answer": result.answer,
        "memories": [
            {
                "score": hit.score,
                "id": hit.record.id,
                "captured_at": hit.record.captured_at.isoformat(),
                "source": hit.record.source,
                "caption": hit.record.caption,
                "metadata": hit.record.metadata,
                "image_url": f"/memories/{hit.record.id}/image" if hit.record.image_path else None,
            }
            for hit in result.hits
        ],
    }


@app.get("/addon/summary")
def addon_summary(day: str | None = None):
    target = date.fromisoformat(day) if day else datetime.now().date()
    return get_pipeline().summarize_day(target).model_dump(mode="json")


@app.get("/privacy/capture")
def capture_state():
    store = get_pipeline().store
    return {
        "enabled": store.capture_enabled(),
        "reason": store.get_setting("capture_reason", ""),
    }


@app.post("/privacy/capture")
def set_capture_state(payload: CaptureStateUpdate):
    store = get_pipeline().store
    store.set_capture_enabled(payload.enabled, payload.reason)
    return capture_state()


@app.post("/memories/images")
async def ingest_image(
    image: UploadFile = File(...),
    captured_at: str | None = Form(default=None),
    device_id: str | None = Form(default=None),
):
    if not get_pipeline().store.capture_enabled():
        raise HTTPException(status_code=423, detail="Argus capture is paused")

    suffix = Path(image.filename or "capture.jpg").suffix or ".jpg"
    with tempfile.NamedTemporaryFile(suffix=suffix, delete=False) as tmp:
        tmp.write(await image.read())
        tmp_path = Path(tmp.name)

    timestamp = datetime.fromisoformat(captured_at) if captured_at else None
    metadata = {"device_id": device_id} if device_id else {}
    record = get_pipeline().ingest_image(tmp_path, captured_at=timestamp, metadata=metadata)
    tmp_path.unlink(missing_ok=True)
    return record.model_dump(mode="json")


@app.post("/memories/text")
def ingest_text(payload: dict):
    happened_at = payload.get("happened_at")
    record = get_pipeline().add_text_event(
        text=payload["text"],
        source=payload.get("source", "text"),
        happened_at=datetime.fromisoformat(happened_at) if happened_at else None,
        metadata=payload.get("metadata") or {},
    )
    return record.model_dump(mode="json")


@app.get("/memories/recent")
def recent(limit: int = 20):
    return [record.model_dump(mode="json") for record in get_pipeline().store.recent(limit)]


@app.delete("/memories")
def delete_memories(start: str, end: str):
    deleted = get_pipeline().store.delete_between(
        datetime.fromisoformat(start),
        datetime.fromisoformat(end),
    )
    return {"deleted": deleted, "start": start, "end": end}


@app.get("/search")
def search(q: str, limit: int = 8):
    return [
        {"score": hit.score, "record": hit.record.model_dump(mode="json")}
        for hit in get_pipeline().search(q, limit=limit)
    ]


@app.get("/answer")
def answer(q: str, limit: int = 8):
    return get_pipeline().answer(q, limit=limit).model_dump(mode="json")


@app.get("/graph")
def graph():
    nodes, edges = get_pipeline().store.graph()
    return {
        "nodes": [node.model_dump(mode="json") for node in nodes],
        "edges": [edge.model_dump(mode="json") for edge in edges],
    }


@app.post("/graph/nodes")
def upsert_graph_node(node: GraphNode):
    return get_pipeline().store.upsert_graph_node(node).model_dump(mode="json")


@app.post("/graph/edges")
def upsert_graph_edge(edge: GraphEdge):
    return get_pipeline().store.upsert_graph_edge(edge).model_dump(mode="json")


@app.get("/memories/{memory_id}/image")
def memory_image(memory_id: str):
    record = get_pipeline().store.get(memory_id)
    settings = get_settings()
    if not record or not record.image_path:
        raise HTTPException(status_code=404, detail="memory image not found")

    image_path = record.image_path.resolve()
    image_root = settings.image_dir.resolve()
    if image_root not in image_path.parents and image_path != image_root:
        raise HTTPException(status_code=403, detail="image path is outside Argus image storage")
    if not image_path.exists():
        raise HTTPException(status_code=404, detail="image file not found")
    return FileResponse(image_path)
