from argus.importers import import_ics


def test_import_ics_reads_calendar_event(tmp_path):
    ics = tmp_path / "calendar.ics"
    ics.write_text(
        "\n".join(
            [
                "BEGIN:VCALENDAR",
                "BEGIN:VEVENT",
                "DTSTART:20260611T090000",
                "DTEND:20260611T093000",
                "SUMMARY:Robotics meeting",
                "LOCATION:Lab 2",
                "END:VEVENT",
                "END:VCALENDAR",
            ]
        ),
        encoding="utf-8",
    )

    events = import_ics(ics)

    assert len(events) == 1
    text, happened_at, metadata = events[0]
    assert "Robotics meeting" in text
    assert "Lab 2" in text
    assert happened_at is not None
    assert metadata["summary"] == "Robotics meeting"
