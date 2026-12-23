"""轻量事件总线：发布 / 订阅 + append-only 事件列表。

属于骨架基础设施，不是能力包。能力包通过它通信，不互相 import。
事件结构遵循 contracts/event.schema.json（publish 时自动补 id/timestamp/session_id/success）。
"""

from __future__ import annotations

import uuid
from collections import defaultdict
from collections.abc import Callable
from datetime import datetime, timezone
from typing import Any

Subscriber = Callable[[dict[str, Any]], None]


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


class EventBus:
    """进程内事件总线。publish 同步分发给订阅者，并把事件 append 到列表。"""

    def __init__(self, session_id: str = "default") -> None:
        self.session_id = session_id
        self._subscribers: dict[str, list[Subscriber]] = defaultdict(list)
        self.events: list[dict[str, Any]] = []

    def subscribe(self, event_type: str, callback: Subscriber) -> Callable[[], None]:
        """订阅事件，返回撤销函数（调用即取消订阅；旧调用方可忽略返回值，兼容）。"""
        self._subscribers[event_type].append(callback)

        def dispose() -> None:
            if callback in self._subscribers[event_type]:
                self._subscribers[event_type].remove(callback)

        return dispose

    def publish(self, event: dict[str, Any]) -> dict[str, Any]:
        """发布事件：补全必填字段，存列表，同步调用订阅者。返回补全后的事件。"""
        event.setdefault("id", str(uuid.uuid4()))
        event.setdefault("timestamp", _now())
        event.setdefault("session_id", self.session_id)
        event.setdefault("success", True)
        self.events.append(event)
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
        """清空所有订阅者与事件列表（测试隔离 / Context.reset 用）。"""
        self._subscribers.clear()
        self.events.clear()
