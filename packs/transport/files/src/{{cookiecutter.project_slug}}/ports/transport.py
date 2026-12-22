"""通信抽象：统一的事件发送接口。"""

from __future__ import annotations

from typing import Protocol


class Transport(Protocol):
    """发送事件；具体走进程内、文件桥还是 HTTP 由适配器决定。"""

    def send(self, topic: str, payload: dict[str, object]) -> None:
        """发送一条事件。"""
        ...
