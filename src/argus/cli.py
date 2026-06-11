import argparse
from datetime import datetime
from pathlib import Path

from argus.app_factory import get_pipeline
from argus.importers import import_ics, import_mbox


def main() -> None:
    parser = argparse.ArgumentParser(prog="argus")
    subparsers = parser.add_subparsers(dest="command", required=True)

    ingest = subparsers.add_parser("ingest-image")
    ingest.add_argument("image", type=Path)
    ingest.add_argument("--captured-at")

    text = subparsers.add_parser("add-text")
    text.add_argument("source")
    text.add_argument("text")
    text.add_argument("--happened-at")

    ics = subparsers.add_parser("import-ics")
    ics.add_argument("path", type=Path)

    mbox = subparsers.add_parser("import-mbox")
    mbox.add_argument("path", type=Path)
    mbox.add_argument("--limit", type=int)

    answer = subparsers.add_parser("answer")
    answer.add_argument("question")
    answer.add_argument("--limit", type=int, default=8)

    search = subparsers.add_parser("search")
    search.add_argument("query")
    search.add_argument("--limit", type=int, default=8)

    args = parser.parse_args()
    pipeline = get_pipeline()

    if args.command == "ingest-image":
        captured_at = datetime.fromisoformat(args.captured_at) if args.captured_at else None
        record = pipeline.ingest_image(args.image, captured_at=captured_at)
        print(f"{record.id} {record.captured_at.isoformat()} {record.caption}")
    elif args.command == "add-text":
        happened_at = datetime.fromisoformat(args.happened_at) if args.happened_at else None
        record = pipeline.add_text_event(args.text, args.source, happened_at=happened_at)
        print(f"{record.id} {record.captured_at.isoformat()} {record.caption}")
    elif args.command == "import-ics":
        count = 0
        for text, happened_at, metadata in import_ics(args.path):
            pipeline.add_text_event(text, "calendar", happened_at=happened_at, metadata=metadata)
            count += 1
        print(f"imported {count} calendar events")
    elif args.command == "import-mbox":
        count = 0
        for text, happened_at, metadata in import_mbox(args.path, limit=args.limit):
            pipeline.add_text_event(text, "mail", happened_at=happened_at, metadata=metadata)
            count += 1
        print(f"imported {count} mail messages")
    elif args.command == "answer":
        result = pipeline.answer(args.question, limit=args.limit)
        print(result.answer)
    elif args.command == "search":
        for hit in pipeline.search(args.query, limit=args.limit):
            when = hit.record.captured_at.isoformat()
            print(f"{hit.score:.3f} {when} [{hit.record.source}] {hit.record.caption}")


if __name__ == "__main__":
    main()
