# Argus As A Cleo Add-On

Argus should act as Cleo's episodic memory module, not as a second assistant.

Cleo owns conversation, planning, personality, and user intent. Argus owns local memory capture and retrieval:

- Wearable camera image ingestion.
- Local vision captioning with Ollama.
- Embedding and timeline storage.
- Retrieval over visual, calendar, mail, and future audio records.
- Evidence-backed answers about what happened.

## Service Contract

Run Argus as a local service:

```bash
uvicorn argus.api:app --host 127.0.0.1 --port 8010
```

Cleo can discover the add-on:

```bash
curl http://127.0.0.1:8010/addon/manifest
```

Cleo can ask memory questions:

```bash
curl http://127.0.0.1:8010/addon/query \
  -H "Content-Type: application/json" \
  -d '{"query":"where did I leave my charger?","limit":8}'
```

The response contains:

- `answer`: synthesized local-memory answer.
- `memories`: supporting records with timestamps, source, captions, metadata, scores, and optional image URLs.

Cleo can store its own context in Argus:

```bash
curl http://127.0.0.1:8010/addon/context \
  -H "Content-Type: application/json" \
  -d '{"text":"User asked Cleo to prepare for robotics demo.","source":"cleo"}'
```

Cleo can summarize a day:

```bash
curl "http://127.0.0.1:8010/addon/summary?day=2026-06-11"
```

Cleo can sync Argus graph memory:

```bash
curl http://127.0.0.1:8010/graph
```

Cleo can control capture privacy:

```bash
curl http://127.0.0.1:8010/privacy/capture \
  -H "Content-Type: application/json" \
  -d '{"enabled":false,"reason":"private space"}'
```

## Python Adapter

```python
from argus.cleo_client import CleoArgusClient

argus = CleoArgusClient("http://127.0.0.1:8010")
result = argus.query_memory("what did I do after lunch?")
print(result["answer"])
```

## Suggested Cleo Tool Description

Name: `argus.query_memory`

Use this when the user asks about something they saw, did, misplaced, attended, received in mail, or experienced earlier. Do not use it for general knowledge. Prefer Argus when the question is time-bound, autobiographical, or asks about the user's day.

Name: `argus.ingest_context`

Use this when Cleo learns context that may help future episodic recall, such as user notes, active task context, conversation decisions, or events not captured by the camera.

Name: `argus.sync_graph`

Use this to mirror Argus entities and relationships into Cleo's brain graph. Cleo should keep Argus nodes grouped under `argus` and preserve evidence links when available.

Name: `argus.set_capture`

Use this when the user asks Cleo to pause, resume, or disable wearable capture.

## Boundary

Argus should return evidence, not pretend certainty. Cleo should phrase answers with timestamps and caveats when the retrieved memories are weak.
