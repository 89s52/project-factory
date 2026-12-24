"""持久化审计事件总线：实现 EventBus 接口，publish 时同步写 append-only 哈希链。

与骨架 EventBus duck-typed 兼容，可通过 Context(bus=FileAuditBus(...)) 注入组合根。
双写：内存 events 列表（接口兼容）+ 磁盘哈希链（持久化、防篡改）。
审计日志一旦落盘不可删除——reset() 只清内存，磁盘链保留以保证可追溯。
"""

from __future__ import annotations

import uuid
from collections import defaultdict
from collections.abc import Callable
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from . import audit

Subscriber = Callable[[dict[str, Any]], None]


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


class FileAuditBus:
    """EventBus 接口的持久化实现：内存列表 + 磁盘哈希链双写。"""

    def __init__(self, log_path: Path, session_id: str = "default") -> None:
        self.log_path = Path(log_path)
        self.session_id = session_id
        self._subscribers: dict[str, list[Subscriber]] = defaultdict(list)
        self.events: list[dict[str, Any]] = []

    def subscribe(self, event_type: str, callback: Subscriber) -> Callable[[], None]:
        """订阅事件，返回撤销函数（调用即取消订阅）。"""
        self._subscribers[event_type].append(callback)

        def dispose() -> None:
            if callback in self._subscribers[event_type]:
                self._subscribers[event_type].remove(callback)

        return dispose

    def publish(self, event: dict[str, Any]) -> dict[str, Any]:
        """发布事件：补全必填字段 → 存内存列表 → 写哈希链 → 同步分发订阅者。

        返回补全后（含 prev_hash/hash）的事件。单个订阅者抛错不影响其他订阅者。
        """
        event.setdefault("id", str(uuid.uuid4()))
        event.setdefault("timestamp", _now())
        event.setdefault("session_id", self.session_id)
        event.setdefault("success", True)
        self.events.append(event)
        entry = audit.append(self.log_path, event)
        event["prev_hash"] = entry["prev_hash"]
        event["hash"] = entry["hash"]
        event_type = str(event.get("type", ""))
        for callback in list(self._subscribers.get(event_type, [])):
            try:
                callback(event)
            except Exception:  # noqa: BLE001  单个订阅者抛错不拖死其他订阅者
                continue
        return event

    def of_type(self, event_type: str) -> list[dict[str, Any]]:
        return [e for e in self.events if e.get("type") == event_type]

    def reset(self) -> None:
        """清内存订阅者与事件列表；**不删磁盘审计日志**（append-only，审计不可删）。"""
        self._subscribers.clear()
        self.events.clear()
