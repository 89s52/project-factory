"""第一层：进程内事件总线。"""

from __future__ import annotations

from collections.abc import Callable

Handler = Callable[[dict[str, object]], None]


class InProcTransport:
    """同进程内同步派发，零依赖。"""

    def __init__(self) -> None:
        self._handlers: dict[str, list[Handler]] = {}

    def subscribe(self, topic: str, handler: Handler) -> None:
        """订阅主题。"""
        self._handlers.setdefault(topic, []).append(handler)

    def send(self, topic: str, payload: dict[str, object]) -> None:
        """派发给当前所有订阅者。"""
        for handler in list(self._handlers.get(topic, [])):
            handler(payload)
