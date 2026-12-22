"""分布式执行器：领取 → 执行 → ack/nack。"""

from __future__ import annotations

import time
from collections.abc import Callable
from dataclasses import dataclass

from .ports.queue import Queue

Handler = Callable[[dict[str, object]], None]


@dataclass
class Worker:
    """从队列领取任务并执行；失败自动回队。"""

    queue: Queue
    handler: Handler
    worker_id: str = "worker"
    lease_seconds: int = 60
    poll_seconds: float = 1.0

    def run_once(self) -> bool:
        """处理一条任务；队列为空返回 False。"""
        claimed = self.queue.claim(self.lease_seconds)
        if claimed is None:
            return False
        try:
            self.handler(claimed.payload)
        except Exception:
            self.queue.nack(claimed.id)
        else:
            self.queue.ack(claimed.id)
        return True

    def run_forever(self) -> None:
        """常驻轮询，直到进程被停止。"""
        while True:
            if not self.run_once():
                time.sleep(self.poll_seconds)
