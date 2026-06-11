import mailbox
from datetime import datetime
from email.header import decode_header
from email.utils import parsedate_to_datetime
from pathlib import Path


def import_ics(path: Path) -> list[tuple[str, datetime | None, dict[str, str]]]:
    events = []
    current: dict[str, str] | None = None
    for line in _unfold_ics(path.read_text(encoding="utf-8", errors="replace").splitlines()):
        if line == "BEGIN:VEVENT":
            current = {}
        elif line == "END:VEVENT" and current is not None:
            events.append(_ics_event_to_text(current))
            current = None
        elif current is not None and ":" in line:
            key, value = line.split(":", 1)
            current[key.split(";", 1)[0]] = value
    return events


def import_mbox(path: Path, limit: int | None = None) -> list[tuple[str, datetime | None, dict[str, str]]]:
    messages = []
    for index, message in enumerate(mailbox.mbox(path)):
        if limit is not None and index >= limit:
            break
        subject = _decode_header(message.get("subject", "(no subject)"))
        sender = _decode_header(message.get("from", "unknown sender"))
        date = _message_datetime(message.get("date"))
        snippet = _message_snippet(message)
        text = f"Email from {sender}: {subject}"
        if snippet:
            text = f"{text}\n{snippet}"
        messages.append(
            (
                text,
                date,
                {
                    "sender": sender,
                    "subject": subject,
                },
            )
        )
    return messages


def _unfold_ics(lines: list[str]) -> list[str]:
    unfolded: list[str] = []
    for line in lines:
        if line.startswith((" ", "\t")) and unfolded:
            unfolded[-1] += line[1:]
        else:
            unfolded.append(line.strip())
    return unfolded


def _ics_event_to_text(event: dict[str, str]) -> tuple[str, datetime | None, dict[str, str]]:
    summary = _ics_unescape(event.get("SUMMARY", "Calendar event"))
    location = _ics_unescape(event.get("LOCATION", ""))
    description = _ics_unescape(event.get("DESCRIPTION", ""))
    start = _parse_ics_datetime(event.get("DTSTART"))
    end = _parse_ics_datetime(event.get("DTEND"))
    time_part = ""
    if start and end:
        time_part = f" from {start.isoformat()} to {end.isoformat()}"
    elif start:
        time_part = f" at {start.isoformat()}"
    place_part = f" in {location}" if location else ""
    text = f"Calendar event{time_part}: {summary}{place_part}"
    if description:
        text = f"{text}\n{description}"
    return text, start, {"summary": summary, "location": location}


def _parse_ics_datetime(value: str | None) -> datetime | None:
    if not value:
        return None
    try:
        if value.endswith("Z"):
            return datetime.strptime(value, "%Y%m%dT%H%M%SZ")
        if "T" in value:
            return datetime.strptime(value, "%Y%m%dT%H%M%S")
        return datetime.strptime(value, "%Y%m%d")
    except ValueError:
        return None


def _ics_unescape(value: str) -> str:
    return (
        value.replace("\\n", "\n")
        .replace("\\N", "\n")
        .replace("\\,", ",")
        .replace("\\;", ";")
        .replace("\\\\", "\\")
    )


def _decode_header(value: str) -> str:
    parts = []
    for content, encoding in decode_header(value):
        if isinstance(content, bytes):
            parts.append(content.decode(encoding or "utf-8", errors="replace"))
        else:
            parts.append(content)
    return "".join(parts)


def _message_datetime(value: str | None) -> datetime | None:
    if not value:
        return None
    try:
        return parsedate_to_datetime(value)
    except (TypeError, ValueError):
        return None


def _message_snippet(message) -> str:
    body = ""
    if message.is_multipart():
        for part in message.walk():
            if part.get_content_type() == "text/plain":
                body = _payload_text(part)
                break
    else:
        body = _payload_text(message)
    return " ".join(body.split())[:500]


def _payload_text(part) -> str:
    payload = part.get_payload(decode=True)
    if payload is None:
        return ""
    charset = part.get_content_charset() or "utf-8"
    return payload.decode(charset, errors="replace")
