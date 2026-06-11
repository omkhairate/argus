#!/usr/bin/env python3
import argparse
import json
import subprocess
import time
from datetime import datetime, timezone
from pathlib import Path

import requests


def capture_image(output_path: Path) -> None:
    command = [
        "libcamera-still",
        "--nopreview",
        "--timeout",
        "1000",
        "--width",
        "1280",
        "--height",
        "720",
        "-o",
        str(output_path),
    ]
    subprocess.run(command, check=True)


def upload_image(backend: str, image_path: Path, metadata_path: Path) -> None:
    metadata = json.loads(metadata_path.read_text())
    with image_path.open("rb") as image_file:
        response = requests.post(
            f"{backend.rstrip('/')}/memories/images",
            files={"image": (image_path.name, image_file, "image/jpeg")},
            data=metadata,
            timeout=60,
        )
    response.raise_for_status()


def capture_enabled(backend: str) -> bool:
    response = requests.get(f"{backend.rstrip('/')}/privacy/capture", timeout=10)
    response.raise_for_status()
    return bool(response.json().get("enabled", True))


def save_metadata(image_path: Path, captured_at: str, device_id: str) -> Path:
    metadata_path = image_path.with_suffix(".json")
    metadata_path.write_text(
        json.dumps({"captured_at": captured_at, "device_id": device_id}, sort_keys=True),
        encoding="utf-8",
    )
    return metadata_path


def pending_images(buffer_dir: Path) -> list[Path]:
    return sorted(buffer_dir.glob("*.jpg"))


def flush_pending(backend: str, buffer_dir: Path) -> int:
    uploaded = 0
    for image_path in pending_images(buffer_dir):
        metadata_path = image_path.with_suffix(".json")
        if not metadata_path.exists():
            continue
        upload_image(backend, image_path, metadata_path)
        image_path.unlink(missing_ok=True)
        metadata_path.unlink(missing_ok=True)
        uploaded += 1
        print(f"uploaded {image_path.name}", flush=True)
    return uploaded


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--backend", required=True)
    parser.add_argument("--interval", type=float, default=5.0)
    parser.add_argument("--device-id", default="pi-zero-wh-glasses")
    parser.add_argument("--buffer-dir", type=Path, default=Path("./captures"))
    args = parser.parse_args()

    args.buffer_dir.mkdir(parents=True, exist_ok=True)
    while True:
        try:
            flush_pending(args.backend, args.buffer_dir)
        except Exception as exc:
            print(f"pending upload failed: {exc}", flush=True)

        try:
            if not capture_enabled(args.backend):
                print("capture paused by backend privacy control", flush=True)
                time.sleep(args.interval)
                continue
        except Exception as exc:
            print(f"capture state check failed: {exc}", flush=True)

        captured_at = datetime.now(timezone.utc).isoformat()
        image_path = args.buffer_dir / f"{datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')}.jpg"
        try:
            capture_image(image_path)
            save_metadata(image_path, captured_at, args.device_id)
            flush_pending(args.backend, args.buffer_dir)
        except Exception as exc:
            print(f"capture/upload failed: {exc}", flush=True)
        time.sleep(args.interval)


if __name__ == "__main__":
    main()
