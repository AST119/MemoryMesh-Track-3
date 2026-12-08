from __future__ import annotations

from datetime import datetime, timezone

from app.temporal import (
    build_temporal_report,
    classify_memory,
    temporal_relation,
    window_contains,
    windows_overlap,
)

from conftest import sample_memory


def test_half_open_windows():
    memory = sample_memory(
        valid_from="2024-01-01T00:00:00Z",
        valid_until="2025-01-01T00:00:00Z",
    )
    assert window_contains(memory, datetime(2024, 6, 1, tzinfo=timezone.utc))
    assert not window_contains(memory, datetime(2025, 1, 1, tzinfo=timezone.utc))
    assert classify_memory(memory, datetime(2025, 1, 1, tzinfo=timezone.utc)) == "historical"


def test_open_window_is_current():
    memory = sample_memory(valid_from="2024-01-01T00:00:00Z", valid_until=None)
    assert classify_memory(memory, datetime(2026, 12, 8, tzinfo=timezone.utc)) == "active"


def test_future_window():
    memory = sample_memory(valid_from="2027-01-01T00:00:00Z", valid_until=None)
    assert classify_memory(memory, datetime(2026, 12, 8, tzinfo=timezone.utc)) == "future"


def test_overlap():
    old = sample_memory(
        "old",
        valid_from="2024-01-01T00:00:00Z",
        valid_until="2025-06-01T00:00:00Z",
    )
    new = sample_memory(
        "new",
        value="3.12",
        valid_from="2025-06-01T00:00:00Z",
        valid_until=None,
    )
    assert not windows_overlap(old, new)


def test_assumed_successor_from_change_event():
    existing = sample_memory(
        valid_from="2024-01-15T00:00:00Z",
        valid_until=None,
    )
    candidate = sample_memory(
        "new",
        value="3.12",
        valid_from="2025-06-01T00:00:00Z",
        valid_until=None,
        transition=True,
    )
    relation = temporal_relation(candidate, existing, datetime(2026, 12, 8, tzinfo=timezone.utc))
    assert relation["relation"] == "assumed_successor"
    assert relation["inferred_end"] == "2025-06-01T00:00:00Z"


def test_temporal_report_summary():
    existing = sample_memory("old", valid_from="2024-01-01T00:00:00Z", valid_until=None)
    candidate = sample_memory(
        "new",
        value="3.12",
        valid_from="2025-06-01T00:00:00Z",
        transition=True,
    )
    report = build_temporal_report(candidate, [existing], datetime(2026, 12, 8, tzinfo=timezone.utc))
    assert report["summary"] == "temporal_successor"
    assert report["historical_ids"] == ["old"]
