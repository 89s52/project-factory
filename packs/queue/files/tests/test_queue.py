"""文件队列测试：用假时钟，不 sleep。"""

import os
import time
from pathlib import Path

import pytest

from {{ cookiecutter.project_slug }}.adapters.file_queue import FileQueue
from {{ cookiecutter.project_slug }}.errors import NotFoundError


class FakeClock:
    """可控时钟。"""

    def __init__(self) -> None:
        self.now = 1000.0

    def __call__(self) -> float:
        return self.now


@pytest.fixture
def clock() -> FakeClock:
    return FakeClock()


@pytest.fixture
def queue(tmp_path: Path, clock: FakeClock) -> FileQueue:
    return FileQueue(tmp_path / "queue", clock=clock)


def test_push_then_claim(queue: FileQueue) -> None:
    """入队后能领取到原样的 payload。"""
    task_id = queue.push({"task": "demo"})
    claimed = queue.claim()
    assert claimed is not None
    assert claimed.id == task_id
    assert claimed.payload == {"task": "demo"}
    assert claimed.attempt == 0


def test_claim_empty_returns_none(queue: FileQueue) -> None:
    """空队列领取返回 None。"""
    assert queue.claim() is None


def test_ack_removes_task(queue: FileQueue) -> None:
    """ack 后任务不再处于处理中。"""
    queue.push({"task": "demo"})
    claimed = queue.claim()
    assert claimed is not None
    queue.ack(claimed.id)
    assert queue.stats() == {"pending": 0, "claimed": 0}


def test_ack_missing_raises(queue: FileQueue) -> None:
    """重复 ack 抛 NotFoundError。"""
    with pytest.raises(NotFoundError):
        queue.ack("missing")


def test_nack_requeues_with_attempt(queue: FileQueue) -> None:
    """nack 后任务回到待领取，重试次数加一。"""
    queue.push({"task": "demo"})
    claimed = queue.claim()
    assert claimed is not None
    queue.nack(claimed.id)
    assert queue.stats()["pending"] == 1
    again = queue.claim()
    assert again is not None
    assert again.attempt == 1


def test_expired_lease_is_recovered(queue: FileQueue, clock: FakeClock) -> None:
    """租约过期后任务自动回到待领取。"""
    queue.push({"task": "demo"})
    claimed = queue.claim(lease_seconds=5)
    assert claimed is not None
    clock.now += 10
    assert queue.stats() == {"pending": 1, "claimed": 0}
    assert queue.claim() is not None


def test_renew_extends_lease(queue: FileQueue) -> None:
    """续租后任务不会被回收。"""
    queue.push({"task": "demo"})
    claimed = queue.claim(lease_seconds=5)
    assert claimed is not None
    queue.renew(claimed.id, lease_seconds=60)
    assert queue.stats() == {"pending": 0, "claimed": 1}


def test_fresh_lock_blocks_claim(tmp_path: Path, clock: FakeClock) -> None:
    """他人持锁未过时，不抢同一任务。"""
    queue = FileQueue(tmp_path / "queue", clock=clock)
    task_id = queue.push({"task": "demo"})
    (tmp_path / "queue" / "locks" / task_id).mkdir()
    assert queue.claim() is None


def test_stale_lock_is_taken_over(tmp_path: Path, clock: FakeClock) -> None:
    """进程崩溃遗留的旧锁超时后可被接管。"""
    queue = FileQueue(tmp_path / "queue", clock=clock, stale_lock_seconds=1.0)
    task_id = queue.push({"task": "demo"})
    lock = tmp_path / "queue" / "locks" / task_id
    lock.mkdir()
    old = time.time() - 30
    os.utime(lock, (old, old))
    claimed = queue.claim()
    assert claimed is not None
    assert claimed.id == task_id


def test_idempotency_key_returns_same_id(queue: FileQueue) -> None:
    """同幂等键重复入队只产生一条任务，返回同一 id。"""
    first = queue.push({"task": "a"}, idempotency_key="order-1")
    second = queue.push({"task": "a"}, idempotency_key="order-1")
    assert first == second
    assert queue.stats() == {"pending": 1, "claimed": 0}


def test_different_idempotency_keys_distinct(queue: FileQueue) -> None:
    """不同幂等键生成不同任务。"""
    a = queue.push({"task": "a"}, idempotency_key="k-a")
    b = queue.push({"task": "b"}, idempotency_key="k-b")
    assert a != b
    assert queue.stats() == {"pending": 2, "claimed": 0}


def test_idempotency_key_dedup_after_claim(queue: FileQueue) -> None:
    """任务被领取后（在 claimed 目录）仍按幂等键去重。"""
    task_id = queue.push({"task": "a"}, idempotency_key="k-1")
    assert queue.claim() is not None
    again = queue.push({"task": "a"}, idempotency_key="k-1")
    assert again == task_id
    assert queue.stats() == {"pending": 0, "claimed": 1}


def test_claim_filters_by_capabilities(queue: FileQueue) -> None:
    """按能力领取只返回能力匹配的任务。"""
    gpu_id = queue.push({"task": "gpu"}, capabilities=["gpu"])
    cpu_id = queue.push({"task": "cpu"}, capabilities=["cpu"])
    got = queue.claim(capabilities=["cpu"])
    assert got is not None
    assert got.id == cpu_id
    assert queue.stats() == {"pending": 1, "claimed": 1}
    assert queue.claim(capabilities=["cpu"]) is None
    gpu = queue.claim(capabilities=["gpu"])
    assert gpu is not None
    assert gpu.id == gpu_id


def test_claim_capabilities_subset_match(queue: FileQueue) -> None:
    """任务能力是 worker 能力子集时才可领取。"""
    queue.push({"task": "render"}, capabilities=["gpu", "mem"])
    assert queue.claim(capabilities=["gpu"]) is None
    got = queue.claim(capabilities=["gpu", "mem", "cpu"])
    assert got is not None


def test_claim_without_capabilities_matches_all(queue: FileQueue) -> None:
    """不传 capabilities 不过滤，任意任务都能领。"""
    queue.push({"task": "gpu"}, capabilities=["gpu"])
    got = queue.claim()
    assert got is not None
    assert got.payload == {"task": "gpu"}


def test_capabilities_read_from_payload(queue: FileQueue) -> None:
    """未显式传 capabilities 时从 payload 读取。"""
    queue.push({"task": "x", "capabilities": ["alpha"]})
    assert queue.claim(capabilities=["beta"]) is None
    got = queue.claim(capabilities=["alpha"])
    assert got is not None
