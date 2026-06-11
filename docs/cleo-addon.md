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
uvicorn argus.api:app --host 127.0.0.1 --port 8000
```

Cleo can discover the add-on:

```bash
curl http://127.0.0.1:8000/addon/manifest
```

Cleo can ask memory questions:

```bash
curl http://127.0.0.1:8000/addon/query \
  -H "Content-Type: application/json" \
  -d '{"query":"where did I leave my charger?","limit":8}'
```

The response contains:

- `answer`: synthesized local-memory answer.
- `memories`: supporting records with timestamps, source, captions, metadata, scores, and optional image URLs.

## Python Adapter

```python
from argus.cleo_client import CleoArgusClient

argus = CleoArgusClient("http://127.0.0.1:8000")
result = argus.query_memory("what did I do after lunch?")
print(result["answer"])
```

## Suggested Cleo Tool Description

Name: `argus.query_memory`

Use this when the user asks about something they saw, did, misplaced, attended, received in mail, or experienced earlier. Do not use it for general knowledge. Prefer Argus when the question is time-bound, autobiographical, or asks about the user's day.

## Boundary

Argus should return evidence, not pretend certainty. Cleo should phrase answers with timestamps and caveats when the retrieved memories are weak.
