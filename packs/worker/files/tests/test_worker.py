"""执行器测试：成功 ack、失败 nack、空队列退出。"""

from pathlib import Path

from {{ cookiecutter.project_slug }}.entrypoints.worker import main as worker_main
from {{ cookiecutter.project_slug }}.ports.queue import Claimed
from {{ cookiecutter.project_slug }}.worker import Worker


class FakeQueue:
    """只实现 Worker 用到的三个方法。"""

    def __init__(self, tasks: list[Claimed] | None = None) -> None:
        self._tasks = list(tasks or [])
        self.acked: list[str] = []
        self.nacked: list[str] = []

    def claim(self, lease_seconds: int = 60) -> Claimed | None:
        return self._tasks.pop(0) if self._tasks else None

    def ack(self, task_id: str) -> None:
        self.acked.append(task_id)

    def nack(self, task_id: str) -> None:
        self.nacked.append(task_id)


def test_run_once_acks_on_success() -> None:
    """处理成功应 ack。"""
    queue = FakeQueue([Claimed(id="t1", payload={"x": 1}, attempt=0)])
    handled: list[dict[str, object]] = []
    worker = Worker(queue=queue, handler=handled.append)

    assert worker.run_once() is True
    assert handled == [{"x": 1}]
    assert queue.acked == ["t1"]


def test_run_once_nacks_on_failure() -> None:
    """处理抛异常应 nack。"""
    queue = FakeQueue([Claimed(id="t1", payload={}, attempt=0)])

    def explode(payload: dict[str, object]) -> None:
        raise ValueError("boom")

    worker = Worker(queue=queue, handler=explode)

    assert worker.run_once() is True
    assert queue.nacked == ["t1"]


def test_run_once_empty_returns_false() -> None:
    """空队列返回 False。"""
    assert Worker(queue=FakeQueue(), handler=lambda payload: None).run_once() is False


def test_worker_entrypoint_once(tmp_path: Path) -> None:
    """命令行入口处理空队列后正常退出。"""
    assert worker_main(["--root", str(tmp_path / "queue"), "--once"]) == 0
