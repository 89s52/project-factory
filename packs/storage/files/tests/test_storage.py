"""存储适配器一致性测试：同一套用例跑两个实现 + outbox 测试。"""

import json
from pathlib import Path
from typing import Any

import pytest
from sqlalchemy import MetaData, create_engine

from {{ cookiecutter.project_slug }}.adapters.local_file import LocalFileStore
from {{ cookiecutter.project_slug }}.adapters.outbox import (
    MAX_RETRIES,
    STATUS_DEAD_LETTER,
    STATUS_DISPATCHED,
    STATUS_PENDING,
    Outbox,
    OutboxBus,
    OutboxDispatcher,
    _load_envelope,
    build_outbox_table,
)
from {{ cookiecutter.project_slug }}.adapters.sqlite_store import SqliteStore
from {{ cookiecutter.project_slug }}.errors import NotFoundError, ValidationError
from {{ cookiecutter.project_slug }}.ports.store import Store


@pytest.fixture(params=["local_file", "sqlite"])
def store(request: pytest.FixtureRequest, tmp_path: Path) -> Store:
    """按参数返回两种存储实现。"""
    if request.param == "local_file":
        return LocalFileStore(tmp_path / "files")
    return SqliteStore(tmp_path / "store.db")


def test_roundtrip(store: Store) -> None:
    """写入后可读、可判断存在、可列出。"""
    store.put("a.txt", b"hello")
    assert store.get("a.txt") == b"hello"
    assert store.exists("a.txt")
    assert store.list() == ["a.txt"]


def test_list_by_prefix(store: Store) -> None:
    """只返回匹配前缀的 key。"""
    store.put("run-1.json", b"x")
    store.put("run-2.json", b"y")
    store.put("other.txt", b"z")
    assert store.list("run-") == ["run-1.json", "run-2.json"]


def test_delete(store: Store) -> None:
    """删除后不再存在。"""
    store.put("a.txt", b"hello")
    store.delete("a.txt")
    assert not store.exists("a.txt")


def test_get_missing_raises(store: Store) -> None:
    """读取不存在的 key 抛 NotFoundError。"""
    with pytest.raises(NotFoundError):
        store.get("missing")


def test_delete_missing_raises(store: Store) -> None:
    """删除不存在的 key 抛 NotFoundError。"""
    with pytest.raises(NotFoundError):
        store.delete("missing")


def test_local_file_rejects_path_key(tmp_path: Path) -> None:
    """本地文件实现拒绝带路径分隔符的 key。"""
    with pytest.raises(ValidationError):
        LocalFileStore(tmp_path / "files").put("a/b", b"x")


# ──────────────────────────── outbox 测试 ────────────────────────────


def _fail(_env: dict[str, Any]) -> None:
    """总是抛错的投递回调，模拟下游不可用。"""
    raise RuntimeError("boom")


@pytest.fixture
def outbox(tmp_path: Path) -> tuple[Any, Outbox]:
    """建一个 sqlite 文件库 + outbox 表，返回 (engine, Outbox)。"""
    engine = create_engine(f"sqlite:///{tmp_path / 'outbox.db'}")
    metadata = MetaData()
    table = build_outbox_table(metadata)
    metadata.create_all(engine)
    return engine, Outbox(table)


def _fetch_row(engine: Any, table: Any, event_id: int) -> dict[str, Any]:
    with engine.connect() as conn:
        return dict(conn.execute(table.select().where(table.c.id == event_id)).mappings().one())


def test_load_envelope_parses_str_and_passes_dict() -> None:
    """envelope 还原：str 走 json 解析，dict 原样透传。"""
    assert _load_envelope('{"a": 1}') == {"a": 1}
    assert _load_envelope({"a": 1}) == {"a": 1}


def test_build_outbox_table_is_idempotent() -> None:
    """同名表重复注册返回同一张表。"""
    metadata = MetaData()
    assert build_outbox_table(metadata) is build_outbox_table(metadata)


def test_outbox_insert_and_pending_query(outbox: tuple[Any, Outbox]) -> None:
    """insert 后 pending 能查到，字段齐全。"""
    engine, ob = outbox
    with engine.connect() as conn:
        event_id = ob.insert(
            conn,
            name="user.created",
            envelope={"type": "user.created", "id": "u1"},
            tenant="t1",
        )
        conn.commit()
        rows = ob.pending(conn)
    assert len(rows) == 1
    row = rows[0]
    assert row["id"] == event_id
    assert row["name"] == "user.created"
    assert row["tenant"] == "t1"
    assert row["status"] == STATUS_PENDING
    assert row["retry_count"] == 0
    assert json.loads(row["envelope"]) == {"type": "user.created", "id": "u1"}


def test_outbox_insert_without_commit_rolls_back(outbox: tuple[Any, Outbox]) -> None:
    """同事务语义：不 commit 则 outbox 行不存在（与业务写入同生共死）。"""
    engine, ob = outbox
    with engine.connect() as conn:
        ob.insert(conn, name="x", envelope={"type": "x"})
        conn.rollback()
        rows = ob.pending(conn)
    assert rows == []


def test_mark_dispatched_removes_from_pending(outbox: tuple[Any, Outbox]) -> None:
    """mark_dispatched 后置 dispatched，不再被 pending 选中。"""
    engine, ob = outbox
    with engine.connect() as conn:
        event_id = ob.insert(conn, name="x", envelope={"type": "x"})
        conn.commit()
        ob.mark_dispatched(conn, event_id)
        conn.commit()
    row = _fetch_row(engine, ob.table, event_id)
    assert row["status"] == STATUS_DISPATCHED
    assert row["dispatched_at"] is not None
    with engine.connect() as conn:
        assert ob.pending(conn) == []


def test_mark_retry_increments_and_stays_pending(outbox: tuple[Any, Outbox]) -> None:
    """mark_retry 递增 retry_count，next_retry_at 置 NULL，仍可被 pending 选中。"""
    engine, ob = outbox
    with engine.connect() as conn:
        event_id = ob.insert(conn, name="x", envelope={"type": "x"})
        conn.commit()
        ob.mark_retry(conn, event_id, retry_count=0)
        conn.commit()
    row = _fetch_row(engine, ob.table, event_id)
    assert row["status"] == STATUS_PENDING
    assert row["retry_count"] == 1
    assert row["next_retry_at"] is None
    with engine.connect() as conn:
        assert len(ob.pending(conn)) == 1


def test_mark_dead_letter_excludes_from_pending(outbox: tuple[Any, Outbox]) -> None:
    """mark_dead_letter 后进死信，不再被 pending 选中。"""
    engine, ob = outbox
    with engine.connect() as conn:
        event_id = ob.insert(conn, name="x", envelope={"type": "x"})
        conn.commit()
        ob.mark_dead_letter(conn, event_id)
        conn.commit()
    row = _fetch_row(engine, ob.table, event_id)
    assert row["status"] == STATUS_DEAD_LETTER
    assert row["dead_letter_at"] is not None
    with engine.connect() as conn:
        assert ob.pending(conn) == []


def test_dispatcher_dispatches_success(outbox: tuple[Any, Outbox]) -> None:
    """投递成功 → dispatched，返回计数。"""
    engine, ob = outbox
    received: list[str] = []
    with engine.connect() as conn:
        ob.insert(conn, name="a", envelope={"type": "a"})
        conn.commit()
    dispatcher = OutboxDispatcher(ob, engine, lambda env: received.append(env["type"]))
    assert dispatcher.dispatch_pending() == 1
    assert received == ["a"]
    with engine.connect() as conn:
        assert ob.pending(conn) == []


def test_dispatcher_retry_then_recovers(outbox: tuple[Any, Outbox]) -> None:
    """失败 → retry_count++；恢复后再次投递成功。"""
    engine, ob = outbox
    state = {"fail": True}
    received: list[str] = []

    def callback(env: dict[str, Any]) -> None:
        if state["fail"]:
            raise RuntimeError("boom")
        received.append(env["type"])

    with engine.connect() as conn:
        event_id = ob.insert(conn, name="a", envelope={"type": "a"})
        conn.commit()
    dispatcher = OutboxDispatcher(ob, engine, callback)
    assert dispatcher.dispatch_pending() == 0  # 失败不计 dispatched
    assert _fetch_row(engine, ob.table, event_id)["retry_count"] == 1
    state["fail"] = False
    assert dispatcher.dispatch_pending() == 1
    assert received == ["a"]


def test_dispatcher_dead_letter_after_max_retries(outbox: tuple[Any, Outbox]) -> None:
    """持续失败超过 MAX_RETRIES → 进死信。"""
    engine, ob = outbox
    with engine.connect() as conn:
        event_id = ob.insert(conn, name="a", envelope={"type": "a"})
        conn.commit()
    dispatcher = OutboxDispatcher(ob, engine, _fail)
    for _ in range(MAX_RETRIES + 1):
        dispatcher.dispatch_pending()
    row = _fetch_row(engine, ob.table, event_id)
    assert row["status"] == STATUS_DEAD_LETTER
    assert row["retry_count"] == MAX_RETRIES
    with engine.connect() as conn:
        assert ob.pending(conn) == []


def test_dispatcher_isolates_failure_per_event(outbox: tuple[Any, Outbox]) -> None:
    """一条失败不阻塞同批其他事件投递。"""
    engine, ob = outbox
    with engine.connect() as conn:
        id_ok1 = ob.insert(conn, name="ok", envelope={"type": "ok1"})
        id_bad = ob.insert(conn, name="bad", envelope={"type": "bad"})
        id_ok2 = ob.insert(conn, name="ok", envelope={"type": "ok2"})
        conn.commit()
    received: list[int] = []

    def callback(env: dict[str, Any]) -> None:
        if env["type"] == "bad":
            raise RuntimeError("boom")
        received.append(int(env["type"][-1]))

    dispatcher = OutboxDispatcher(ob, engine, callback)
    assert dispatcher.dispatch_pending() == 2  # ok1 + ok2
    assert received == [1, 2]
    assert _fetch_row(engine, ob.table, id_ok1)["status"] == STATUS_DISPATCHED
    assert _fetch_row(engine, ob.table, id_ok2)["status"] == STATUS_DISPATCHED
    assert _fetch_row(engine, ob.table, id_bad)["status"] == STATUS_PENDING
    assert _fetch_row(engine, ob.table, id_bad)["retry_count"] == 1


def test_outbox_bus_publish_persists_and_dispatches(tmp_path: Path) -> None:
    """OutboxBus.publish：补全字段、同步分发、持久化到 outbox 表。"""
    engine = create_engine(f"sqlite:///{tmp_path / 'bus.db'}")
    bus = OutboxBus(engine, session_id="s1")
    received: list[str] = []
    dispose = bus.subscribe("user.created", lambda e: received.append(e["id"]))
    event = bus.publish({"type": "user.created", "data": "x"})

    assert "id" in event and "timestamp" in event
    assert event["session_id"] == "s1"
    assert event["success"] is True
    assert len(bus.events) == 1
    assert bus.of_type("user.created")[0]["data"] == "x"
    assert received == [event["id"]]

    # 持久化：outbox 表里有一条 pending
    with engine.connect() as conn:
        rows = conn.execute(bus.table.select()).mappings().all()
    assert len(rows) == 1
    assert rows[0]["status"] == STATUS_PENDING
    assert json.loads(rows[0]["envelope"])["type"] == "user.created"

    # 撤销订阅后不再收到
    dispose()
    received.clear()
    bus.publish({"type": "user.created", "data": "y"})
    assert received == []


def test_outbox_bus_subscriber_exception_isolated(tmp_path: Path) -> None:
    """单个订阅者抛错不影响其他订阅者，也不阻断 publish。"""
    engine = create_engine(f"sqlite:///{tmp_path / 'bus2.db'}")
    bus = OutboxBus(engine)
    seen: list[str] = []
    bus.subscribe("e", _fail)
    bus.subscribe("e", lambda e: seen.append(e["type"]))
    event = bus.publish({"type": "e"})
    assert seen == ["e"]
    assert event["success"] is True


def test_outbox_bus_reset_clears_memory(tmp_path: Path) -> None:
    """reset 清空内存列表与订阅者；outbox 表行保留（重启可重投）。"""
    engine = create_engine(f"sqlite:///{tmp_path / 'bus3.db'}")
    bus = OutboxBus(engine)
    bus.subscribe("e", lambda _: None)
    bus.publish({"type": "e"})
    assert len(bus.events) == 1
    bus.reset()
    assert bus.events == []
    assert bus.of_type("e") == []
    with engine.connect() as conn:
        rows = conn.execute(bus.table.select()).mappings().all()
    assert len(rows) == 1  # 持久化行不被 reset 清空
