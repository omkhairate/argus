# Architecture

## Components

### Pi Agent

Responsibilities:

- Capture an image every N seconds.
- Add timestamp and device metadata.
- Upload to backend.
- Keep local files when upload fails.

The Pi should not run heavy captioning. A Raspberry Pi Zero WH has limited CPU and RAM, so offloading keeps battery and latency sane.

### Backend

Responsibilities:

- Accept images and future text/audio/context events.
- Store raw images locally.
- Caption images through a local Ollama vision model.
- Embed searchable text through a local Ollama embedding model.
- Store records in SQLite.
- Serve recent memories and semantic search.
- Synthesize answers from retrieved memories with a local Ollama text model.

### Retrieval

The search text combines:

- Timestamp.
- Source type.
- Caption or transcript.
- Metadata such as device, calendar event title, mail sender, or location.

For the first version, vector search is done in Python over Ollama embeddings stored in SQLite. This is simple and fine for early testing. Once there are many days of data, switch to Qdrant, LanceDB, Chroma, sqlite-vec, or pgvector.

## Context Sources

Calendar and mail should enter as separate timeline documents, not as hidden prompt magic. For example:

- Calendar: `10:00-10:30 Robotics meeting with Maya in Lab 2`.
- Mail: `09:14 email from Alex: camera module order shipped`.

At query time, visual memories and context events can be retrieved together.

Argus currently supports local `.ics` and `.mbox` imports through the CLI. Cloud sync can come later, but exported-file import is easier to test and keeps credentials out of the first build.

## Audio Extension

Recommended path:

1. Add a USB or I2S microphone.
2. Use voice activity detection instead of recording continuously.
3. Upload short audio chunks.
4. Transcribe server-side.
5. Store transcripts as text events with timestamps.

Until a transcriber is wired in, transcripts can be inserted with:

```bash
python -m argus.cli add-text audio "Transcript text..." --happened-at "2026-06-11T12:00:00+02:00"
```

## Hardware Notes

- Raspberry Pi Zero 2 W would be a much nicer rebuild target than Zero WH.
- Camera Module 3 or a compact Arducam module gives better images than old v1/v2 modules.
- A physical capture LED or obvious recording indicator is worth adding early.
- Battery and heat matter more than the code will admit.
