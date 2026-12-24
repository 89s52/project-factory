"""待发箱（Outbox）：业务写入与事件写入同事务，崩溃不丢事件。

核心原则（借鉴 pm-bo 生产实践）：**业务写入 + outbox 写入同事务**。
禁止"先写业务表 → 再发事件"——中间崩溃即丢事件。

两种用法：

1. **同事务（推荐，生产语义）**：调用方在业务事务里显式调 :meth:`Outbox.insert`，
   业务行与 outbox 行在同一个 connection/事务里 commit，要么都成要么都不成。
2. **持久化不丢（简化版）**：:class:`OutboxBus` 实现 EventBus 接口，publish 时把
   事件写进 outbox 表。但 OutboxBus.publish 用的是自己的连接/事务，无法感知调用方
   的业务事务，所以它只保证"事件持久化不丢"，**不保证**与业务写入同事务。

依赖 sqlalchemy，仅在本包内 import，不进内核。
"""

from __future__ import annotations

import json
import uuid
from collections import defaultdict
from collections.abc import Callable
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import (
    Column,
    DateTime,
    Integer,
    MetaData,
    String,
    Table,
    Text,
    and_,
    func,
    select,
    update,
)

# ── 状态常量 ──
STATUS_PENDING = "pending"  # 待投递（含 retry 退避中）
STATUS_DISPATCHED = "dispatched"  # 投递成功
STATUS_DEAD_LETTER = "dead_letter"  # 超阈值，不再自动投递

MAX_RETRIES = 5  # 超过 5 次进死信

DEFAULT_TABLE_NAME = "outbox"


def _now() -> datetime:
    return datetime.now(UTC)


def _now_iso() -> str:
    return datetime.now(UTC).isoformat()


def build_outbox_table(metadata: MetaData, name: str = DEFAULT_TABLE_NAME) -> Table:
    """在指定 MetaData 上注册 outbox 表（幂等：已存在则返回旧表）。"""
    if name in metadata.tables:
        return metadata.tables[name]
    return Table(
        name,
        metadata,
        Column("id", Integer, primary_key=True, autoincrement=True),
        Column("name", String(128), nullable=False, index=True),
        Column("tenant", String(64), nullable=False, index=True),
        Column("envelope", Text, nullable=False),  # 事件 envelope 的 JSON 字符串
        Column("status", String(16), nullable=False, default=STATUS_PENDING, index=True),
        Column("retry_count", Integer, nullable=False, default=0),
        Column("next_retry_at", DateTime(timezone=True), nullable=True),
        Column("dead_letter_at", DateTime(timezone=True), nullable=True),
        Column(
            "created_at",
            DateTime(timezone=True),
            nullable=False,
            default=lambda: datetime.now(UTC),
        ),
        Column("dispatched_at", DateTime(timezone=True), nullable=True),
    )


def _load_envelope(raw: Any) -> dict[str, Any]:
    """把库里读出的 envelope（str）还原成 dict。"""
    if isinstance(raw, str):
        return json.loads(raw)
    return dict(raw)


class Outbox:
    """outbox 表的同事务写入与状态流转封装。

    所有写操作都在调用方传入的 connection 上执行，**不自行 commit**——
    这样调用方可以把业务写入和 outbox 写入放进同一个事务（同事务语义的关键）。
    """

    def __init__(self, table: Table) -> None:
        self._table = table

    @property
    def table(self) -> Table:
        return self._table

    # ── 写入（同事务）──

    def insert(
        self,
        conn: Any,
        name: str,
        envelope: dict[str, Any] | str,
        *,
        tenant: str = "default",
        status: str = STATUS_PENDING,
    ) -> int:
        """在给定 connection 上插入一条 outbox 记录，返回新行 id。

        envelope 传 dict 时自动 json.dumps；传 str 时原样写入。
        不 commit——由调用方在业务事务里统一 commit。
        """
        payload = (
            envelope if isinstance(envelope, str) else json.dumps(envelope, ensure_ascii=False)
        )
        result = conn.execute(
            self._table.insert().values(
                name=name,
                tenant=tenant,
                envelope=payload,
                status=status,
                retry_count=0,
                created_at=_now(),
            )
        )
        return int(result.inserted_primary_key[0])

    # ── 查询 ──

    def pending(self, conn: Any, limit: int = 100) -> list[dict[str, Any]]:
        """取一批可投递事件：status=pending 且未死信 且（退避到期或无退避）。"""
        stmt = (
            select(self._table)
            .where(self._table.c.status == STATUS_PENDING)
            .where(
                and_(
                    self._table.c.dead_letter_at.is_(None),
                    (self._table.c.next_retry_at.is_(None))
                    | (self._table.c.next_retry_at <= func.now()),
                )
            )
            .order_by(self._table.c.created_at)
            .limit(limit)
        )
        return [dict(row) for row in conn.execute(stmt).mappings().all()]

    # ── 状态流转（dispatcher 用）──

    def mark_dispatched(self, conn: Any, event_id: int) -> None:
        """标记已投递。"""
        conn.execute(
            update(self._table)
            .where(self._table.c.id == event_id)
            .values(status=STATUS_DISPATCHED, dispatched_at=_now())
        )

    def mark_retry(self, conn: Any, event_id: int, retry_count: int) -> None:
        """递增 retry_count；next_retry_at 置 NULL 让下轮立即扫到（退避字段预留）。"""
        conn.execute(
            update(self._table)
            .where(self._table.c.id == event_id)
            .values(retry_count=retry_count + 1, next_retry_at=None)
        )

    def mark_dead_letter(self, conn: Any, event_id: int) -> None:
        """重试超阈值 → 进死信，不再被 pending 选中。"""
        conn.execute(
            update(self._table)
            .where(self._table.c.id == event_id)
            .values(status=STATUS_DEAD_LETTER, dead_letter_at=_now())
        )


class OutboxDispatcher:
    """轻量投递器：扫 pending → 调 callback → 状态流转。

    投递目标抽象为 ``callback(envelope_dict) -> None``，不绑定具体 MQ。
    callback 抛异常视为失败 → retry_count++；超过 max_retries → dead_letter。
    语义：至少一次（at-least-once）。

    一批事件在同一个事务里读取并更新状态，末尾统一 commit；单条失败不影响同批其他条。
    """

    def __init__(
        self,
        outbox: Outbox,
        engine: Any,
        callback: Callable[[dict[str, Any]], None],
        *,
        max_retries: int = MAX_RETRIES,
    ) -> None:
        self._outbox = outbox
        self._engine = engine
        self._callback = callback
        self._max_retries = max_retries

    def dispatch_pending(self, limit: int = 100) -> int:
        """扫一批可投递事件并逐个处理，返回成功投递（dispatched）的数量。"""
        dispatched = 0
        with self._engine.connect() as conn:
            rows = self._outbox.pending(conn, limit)
            for row in rows:
                event_id = int(row["id"])
                retry_count = int(row["retry_count"])
                envelope = _load_envelope(row["envelope"])
                try:
                    self._callback(envelope)
                except Exception:  # noqa: BLE001  投递失败走重试/死信，不向上抛
                    if retry_count >= self._max_retries:
                        self._outbox.mark_dead_letter(conn, event_id)
                    else:
                        self._outbox.mark_retry(conn, event_id, retry_count)
                else:
                    self._outbox.mark_dispatched(conn, event_id)
                    dispatched += 1
            conn.commit()
        return dispatched


class OutboxBus:
    """持久化事件总线：实现 EventBus 接口，publish 时把事件写进 outbox 表。

    与纯内存 EventBus（骨架 ``events.py``）的区别：

    * **EventBus**：进程内 list，重启全丢，无事务保证。
    * **OutboxBus**：publish 把事件 envelope 持久化到 outbox 表（自身一个事务），
      崩溃/重启不丢；可配合 :class:`OutboxDispatcher` 重投。

    ⚠️ 同事务语义：OutboxBus.publish 用的是**自己的连接/事务**，无法感知调用方的
    业务事务，所以它只保证"事件持久化不丢"，**不保证**"与业务写入同事务"。
    要同事务（业务行与事件行要么都成要么都不成），请在业务事务里显式调用
    :meth:`Outbox.insert`，而不是用 OutboxBus.publish。

    duck-typed 实现 EventBus 接口，可通过 ``Context(bus=...)`` 注入。
    """

    def __init__(
        self,
        engine: Any,
        *,
        session_id: str = "default",
        tenant: str = "default",
        metadata: MetaData | None = None,
        table_name: str = DEFAULT_TABLE_NAME,
    ) -> None:
        self.session_id = session_id
        self._tenant = tenant
        self._engine = engine
        self._metadata = metadata or MetaData()
        self._table = build_outbox_table(self._metadata, table_name)
        self._outbox = Outbox(self._table)
        self._table.create(self._engine, checkfirst=True)
        self._subscribers: dict[str, list[Callable[[dict[str, Any]], None]]] = defaultdict(list)
        self.events: list[dict[str, Any]] = []

    @property
    def table(self) -> Table:
        """底层 outbox 表（供检查 / 自建查询用）。"""
        return self._table

    def subscribe(
        self, event_type: str, callback: Callable[[dict[str, Any]], None]
    ) -> Callable[[], None]:
        """订阅事件，返回撤销函数。"""
        self._subscribers[event_type].append(callback)

        def dispose() -> None:
            if callback in self._subscribers[event_type]:
                self._subscribers[event_type].remove(callback)

        return dispose

    def publish(self, event: dict[str, Any]) -> dict[str, Any]:
        """补全必填字段，存内存列表，同步分发给订阅者，并持久化到 outbox。"""
        event.setdefault("id", str(uuid.uuid4()))
        event.setdefault("timestamp", _now_iso())
        event.setdefault("session_id", self.session_id)
        event.setdefault("success", True)
        self.events.append(event)
        event_type = str(event.get("type", ""))
        for callback in list(self._subscribers.get(event_type, [])):
            try:
                callback(event)
            except Exception:  # noqa: BLE001  单个订阅者抛错不拖死其他订阅者
                continue
        # 持久化到 outbox（独立事务，不与调用方业务事务联动）
        with self._engine.connect() as conn:
            self._outbox.insert(
                conn, name=event_type or "event", envelope=event, tenant=self._tenant
            )
            conn.commit()
        return event

    def of_type(self, event_type: str) -> list[dict[str, Any]]:
        return [e for e in self.events if e.get("type") == event_type]

    def reset(self) -> None:
        """清空订阅者与内存事件列表（outbox 表保留，重启后仍可重投）。"""
        self._subscribers.clear()
        self.events.clear()
