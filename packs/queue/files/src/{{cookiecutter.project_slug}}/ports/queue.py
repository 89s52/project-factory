"""队列抽象接口。"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol


@dataclass(frozen=True)
class Claimed:
    """一条被领取的任务。"""

    id: str
    payload: dict[str, object]
    attempt: int


class Queue(Protocol):
    """任务队列契约：push → claim → ack/nack。"""

    def push(
        self,
        payload: dict[str, object],
        idempotency_key: str | None = None,
        capabilities: list[str] | None = None,
    ) -> str:
        """入队，返回任务 id；同 idempotency_key 去重。"""
        ...

    def claim(
        self,
        lease_seconds: int = 60,
        capabilities: list[str] | None = None,
    ) -> Claimed | None:
        """领取一条任务；capabilities 非空时只领能力匹配的，空队列返回 None。"""
        ...

    def renew(self, task_id: str, lease_seconds: int) -> None:
        """续租，防止处理中的任务被回收。"""
        ...

    def ack(self, task_id: str) -> None:
        """确认完成，任务出队。"""
        ...

    def nack(self, task_id: str) -> None:
        """处理失败，任务回到待领取并累计重试次数。"""
        ...

    def stats(self) -> dict[str, int]:
        """返回待领取与处理中的数量。"""
        ...
