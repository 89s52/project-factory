"""observability 能力包测试。"""

from __future__ import annotations

import json

from {{cookiecutter.project_slug}}.observability import (
    EventMetrics,
    load_events,
    metrics,
    query,
    replay,
    trace,
)
from {{cookiecutter.project_slug}}.observability.store import validate_event


def _evt(**overrides) -> dict:  # type: ignore[no-untyped-def]
    base = {
        "id": "e1",
        "timestamp": "2026-01-01T00:00:00+00:00",
        "session_id": "s1",
        "type": "tool_call",
        "actor": "agent-a",
        "success": True,
    }
    base.update(overrides)
    return base


def test_validate_event_compliant() -> None:
    assert validate_event(_evt()) is True


def test_validate_event_missing_fields() -> None:
    assert validate_event({"id": "x"}) is False


def test_validate_event_bad_type() -> None:
    assert validate_event(_evt(type="not_a_type")) is False


def test_validate_event_bad_success() -> None:
    assert validate_event(_evt(success="yes")) is False


def test_validate_event_not_dict() -> None:
    assert validate_event("nope") is False


def test_load_events_missing_dir(tmp_path) -> None:  # type: ignore[no-untyped-def]
    assert load_events(tmp_path / "nope") == []


def test_load_events_empty_dir(tmp_path) -> None:  # type: ignore[no-untyped-def]
    assert load_events(tmp_path) == []


def test_load_events_merges_files_and_skips_bad(tmp_path) -> None:  # type: ignore[no-untyped-def]
    (tmp_path / "a.log").write_text(
        json.dumps(_evt(id="a1")) + "\n" + "not json\n", encoding="utf-8"
    )
    (tmp_path / "b.log").write_text(
        json.dumps(_evt(id="b1", type="illegal_type"))
        + "\n"
        + json.dumps(_evt(id="b2", session_id="s2"))
        + "\n",
        encoding="utf-8",
    )
    events = load_events(tmp_path)
    ids = {e["id"] for e in events}
    assert ids == {"a1", "b2"}  # b1 被 type 校验拦截，"not json" 被跳过


def test_trace_filters_and_sorts() -> None:
    events = [
        _evt(id="e1", session_id="s1", timestamp="2026-01-01T00:00:02+00:00"),
        _evt(id="e2", session_id="s2", timestamp="2026-01-01T00:00:01+00:00"),
        _evt(id="e3", session_id="s1", timestamp="2026-01-01T00:00:01+00:00"),
    ]
    result = trace(events, "s1")
    assert [e["id"] for e in result] == ["e3", "e1"]


def test_query_by_type_actor_success() -> None:
    events = [
        _evt(id="e1", type="tool_call", actor="a", success=True),
        _evt(id="e2", type="review", actor="a", success=False),
        _evt(id="e3", type="tool_call", actor="b", success=True),
    ]
    assert [e["id"] for e in query(events, event_type="tool_call")] == ["e1", "e3"]
    assert [e["id"] for e in query(events, actor="a")] == ["e1", "e2"]
    assert [e["id"] for e in query(events, success=False)] == ["e2"]


def test_query_by_time_range() -> None:
    events = [
        _evt(id="e1", timestamp="2026-01-01T00:00:01+00:00"),
        _evt(id="e2", timestamp="2026-01-01T00:00:05+00:00"),
        _evt(id="e3", timestamp="2026-01-01T00:00:10+00:00"),
    ]
    result = query(events, since="2026-01-01T00:00:03+00:00", until="2026-01-01T00:00:07+00:00")
    assert [e["id"] for e in result] == ["e2"]


def test_metrics_counts_and_rate() -> None:
    events = [
        _evt(id="e1", type="tool_call", success=True),
        _evt(id="e2", type="review", success=False),
        _evt(id="e3", type="tool_call", success=True),
    ]
    m = metrics(events)
    assert m.total == 3
    assert m.success_count == 2
    assert abs(m.success_rate - 2 / 3) < 1e-9
    assert m.by_type == {"tool_call": 2, "review": 1}
    assert isinstance(m, EventMetrics)


def test_metrics_empty() -> None:
    m = metrics([])
    assert m.total == 0
    assert m.success_rate == 0.0
    assert m.by_type == {}


def test_replay_with_and_without_payload() -> None:
    events = [
        _evt(id="e1", timestamp="2026-01-01T00:00:02+00:00", payload={"k": "v"}),
        _evt(id="e2", timestamp="2026-01-01T00:00:01+00:00", success=False),
    ]
    text = replay(events)
    lines = text.split("\n")
    assert lines[0].startswith("[2026-01-01T00:00:01") and "FAIL" in lines[0]
    assert lines[1].startswith("[2026-01-01T00:00:02") and "OK" in lines[1]
    assert '"k": "v"' in lines[1]
