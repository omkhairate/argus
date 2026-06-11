# Argus

Argus is named after Argus Panoptes from Greek mythology: the many-eyed watcher. The project goal is not surveillance, though; it is a private, local-first memory assistant for your own day.

A rebuild of the Raspberry Pi sunglasses memory project: a small camera captures periodic first-person snapshots, a local Ollama backend captions and embeds them, and a query layer retrieves what happened during the day.

## MVP Shape

- Raspberry Pi Zero WH runs a thin capture agent.
- The agent takes a photo every 5 seconds and uploads it to the backend.
- The backend stores the image, creates a scene caption, embeds searchable text, and persists everything locally.
- A query endpoint and CLI retrieve relevant moments using vector search plus time metadata.
- Audio, calendar, and mail are modeled as future context sources that can attach text events to the same memory timeline.

## Why This Split

The Pi Zero WH is great for capture, but weak for modern captioning and embeddings. Keep the glasses code boring and reliable, then run model calls and retrieval on a laptop, home server, or cloud VM.

## Quick Start

```bash
cd /Users/apollo/Documents/cv\ projects/argus
python3 -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
cp .env.example .env
uvicorn argus.api:app --reload
```

Open the web UI at [http://127.0.0.1:8000](http://127.0.0.1:8000).

Upload a test image:

```bash
python -m argus.cli ingest-image path/to/image.jpg --captured-at "2026-06-11T09:30:00+02:00"
```

Search memories:

```bash
python -m argus.cli search "where did I put my laptop charger?"
```

Ask a synthesized question:

```bash
python -m argus.cli answer "what did I do after lunch?"
```

## Ollama Setup

Install Ollama and pull one vision model plus one embedding model:

```bash
ollama pull llama3.2-vision
ollama pull all-minilm
ollama pull llama3.2
```

Make sure Ollama is running:

```bash
ollama serve
```

The backend talks to Ollama at `http://localhost:11434` by default. If Ollama is unavailable and `ARGUS_REQUIRE_OLLAMA=false`, the backend uses deterministic local fallbacks so the rest of the pipeline still works.

## Calendar And Mail Context

Argus can ingest exported calendar and mail files without connecting to cloud APIs:

```bash
python -m argus.cli import-ics calendar-export.ics
python -m argus.cli import-mbox mail-export.mbox --limit 500
```

These become timeline records with sources `calendar` and `mail`, so visual memories and external context can be retrieved together.

## Cleo Add-On

Argus can run as Cleo's local episodic-memory add-on. Start Argus, then have Cleo call:

```bash
curl http://127.0.0.1:8000/addon/manifest
curl http://127.0.0.1:8000/addon/query \
  -H "Content-Type: application/json" \
  -d '{"query":"what did I do after lunch?","limit":8}'
```

See [docs/cleo-addon.md](docs/cleo-addon.md) for the add-on contract and Python adapter.

## Raspberry Pi Capture

On the Pi:

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install requests
python pi_agent/capture_loop.py --backend http://YOUR_SERVER:8000 --interval 5
```

The agent tries `libcamera-still` first because that is the normal camera path on modern Raspberry Pi OS.
If the backend is unreachable, captures remain in the buffer directory with metadata and are retried on the next loop.

## Roadmap

1. Image memory MVP: capture, ingest, caption, embed, search.
2. Daily summaries: compress the day's moments into hour/day summaries.
3. Audio module: periodic or voice-activity-triggered snippets, transcription, speaker/context metadata.
4. Calendar context: import events as timeline documents.
5. Mail context: import selected subjects/senders/snippets with strict privacy filters.
6. On-device buffering: survive network drops and upload later.
7. Web UI: browse the day, search, and inspect retrieved frames.

## Privacy Notes

This kind of device records bystanders and sensitive environments. Keeping captioning and retrieval on your own machine helps, but you should still build visible capture indicators, disable capture in private places, and add deletion/export controls early.
