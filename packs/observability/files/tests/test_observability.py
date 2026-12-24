"""observability 能力包测试。"""

from __future__ import annotations

import json

from {{cookiecutter.project_slug}}.observability import (
    EventMetrics,
    FileAuditBus,
    audit,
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


def test_audit_append_then_verify(tmp_path) -> None:  # type: ignore[no-untyped-def]
    log = tmp_path / "audit.ndjson"
    audit.append(log, {"type": "tool_call", "id": "a1"})
    audit.append(log, {"type": "review", "id": "a2"})
    assert audit.verify(log) is True
    chain = audit.read_chain(log)
    assert len(chain) == 2
    assert chain[0]["prev_hash"] == "0" * 64
    assert chain[1]["prev_hash"] == chain[0]["hash"]
    assert "hash" in chain[0] and "hash" in chain[1]


def test_audit_tamper_fails_verify(tmp_path) -> None:  # type: ignore[no-untyped-def]
    log = tmp_path / "audit.ndjson"
    audit.append(log, {"type": "tool_call", "id": "a1"})
    audit.append(log, {"type": "review", "id": "a2"})
    # 篡改第一条：改字段但不重算 hash → verify 应返回 False
    lines = log.read_text(encoding="utf-8").splitlines()
    rec = json.loads(lines[0])
    rec["id"] = "TAMPERED"
    lines[0] = json.dumps(rec, ensure_ascii=False, separators=(",", ":"))
    log.write_text("\n".join(lines) + "\n", encoding="utf-8")
    assert audit.verify(log) is False


def test_audit_verify_empty(tmp_path) -> None:  # type: ignore[no-untyped-def]
    log = tmp_path / "audit.ndjson"
    assert audit.verify(log) is True  # 空链视为合法
    assert audit.read_chain(log) == []


def test_file_audit_bus_publish_persists_and_queries(tmp_path) -> None:  # type: ignore[no-untyped-def]
    log = tmp_path / "audit.ndjson"
    bus = FileAuditBus(log_path=log, session_id="s1")
    bus.publish({"type": "tool_call", "actor": "a", "id": "e1", "success": True})
    bus.publish({"type": "review", "actor": "a", "success": False})

    assert len(bus.events) == 2
    assert len(bus.of_type("tool_call")) == 1
    assert bus.of_type("review")[0]["success"] is False
    # 补全字段落盘
    chain = audit.read_chain(log)
    assert len(chain) == 2
    assert {c.get("id") for c in chain} == {"e1", chain[1].get("id")}
    assert all("timestamp" in c and "session_id" in c for c in chain)
    assert all(c["session_id"] == "s1" for c in chain)
    # 哈希链完整
    assert audit.verify(log) is True
    # 内存事件也带上链哈希，便于追溯
    assert all("hash" in e and "prev_hash" in e for e in bus.events)


def test_file_audit_bus_subscriber_exception_isolated(tmp_path) -> None:  # type: ignore[no-untyped-def]
    log = tmp_path / "audit.ndjson"
    bus = FileAuditBus(log_path=log)
    calls: list[str] = []

    def boom(_: dict) -> None:
        raise RuntimeError("boom")

    def ok(_: dict) -> None:
        calls.append("ok")

    bus.subscribe("tool_call", boom)
    bus.subscribe("tool_call", ok)
    bus.publish({"type": "tool_call", "id": "e1"})
    assert calls == ["ok"]  # boom 抛错不影响 ok
    assert len(bus.events) == 1
    assert audit.verify(log) is True


def test_file_audit_bus_subscribe_unsubscribe(tmp_path) -> None:  # type: ignore[no-untyped-def]
    log = tmp_path / "audit.ndjson"
    bus = FileAuditBus(log_path=log)
    calls: list[str] = []
    dispose = bus.subscribe("tool_call", lambda _: calls.append("hit"))
    bus.publish({"type": "tool_call", "id": "e1"})
    assert calls == ["hit"]
    dispose()
    bus.publish({"type": "tool_call", "id": "e2"})
    assert calls == ["hit"]  # 撤销后不再触发


def test_file_audit_bus_reset_keeps_disk_log(tmp_path) -> None:  # type: ignore[no-untyped-def]
    log = tmp_path / "audit.ndjson"
    bus = FileAuditBus(log_path=log)
    bus.subscribe("tool_call", lambda _: None)
    bus.publish({"type": "tool_call", "id": "e1"})
    bus.reset()
    assert bus.events == []
    assert not bus._subscribers
    # 磁盘审计链保留且可验证——审计不可删
    assert audit.verify(log) is True
    assert len(audit.read_chain(log)) == 1
