# Rebuild Plan

## Phase 1: Laptop MVP

- Run backend locally.
- Ingest images from disk.
- Generate fallback captions if Ollama is not running.
- Search by natural language.

Done when you can ask: `where was I working this morning?`

## Phase 2: Real Local Captioning

- Pull and run an Ollama vision model.
- Pull and run an Ollama embedding model.
- Verify image captions are useful.
- Tune caption prompt for first-person memory retrieval.
- Add compute controls: lower image resolution, longer capture interval, or batch summaries.

Done when retrieved results point to the right images most of the time.

## Phase 3: Raspberry Pi Capture

- Install Raspberry Pi OS Lite.
- Enable camera.
- Run `pi_agent/capture_loop.py`.
- Add upload retry queue rather than dropping images.

Done when the glasses can capture for an hour and the backend has a searchable timeline.

## Phase 4: Context

- Calendar importer writes text events from `.ics`.
- Mail importer writes filtered text events from `.mbox`.
- Query retrieves visual and context events together.

Done when questions like `what meeting was I going to when I saw the poster?` work.

## Phase 5: Audio

- Add microphone.
- Add VAD and chunking.
- Transcribe chunks.
- Link transcript chunks to nearby images.

Done when visual memories can be searched with nearby speech context.
