"""文件队列：原子写、目录锁、租约回收。"""

from __future__ import annotations

import contextlib
import json
import time
import uuid
from collections.abc import Callable
from pathlib import Path
from typing import cast

from ..errors import NotFoundError
from ..ports.queue import Claimed


def _write_json(path: Path, data: dict[str, object]) -> None:
    """先写临时文件再替换，避免读到半截内容。"""
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_name(path.name + ".tmp")
    temp.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    temp.replace(path)


def _read_json(path: Path) -> dict[str, object]:
    return cast(dict[str, object], json.loads(path.read_text(encoding="utf-8")))


class FileQueue:
    """用目录做队列：pending / claimed / locks。"""

    def __init__(
        self,
        root: Path,
        clock: Callable[[], float] = time.time,
        stale_lock_seconds: float = 60.0,
    ) -> None:
        self._root = root
        self._clock = clock
        self._stale_lock_seconds = stale_lock_seconds
        for name in ("pending", "claimed", "locks"):
            (root / name).mkdir(parents=True, exist_ok=True)

    def push(
        self,
        payload: dict[str, object],
        idempotency_key: str | None = None,
        capabilities: list[str] | None = None,
    ) -> str:
        if idempotency_key:
            existing = self._find_by_idempotency_key(idempotency_key)
            if existing is not None:
                return existing
        task_id = uuid.uuid4().hex
        _write_json(
            self._root / "pending" / f"{task_id}.json",
            {
                "id": task_id,
                "payload": payload,
                "attempt": 0,
                "created_at": self._clock(),
                "idempotency_key": idempotency_key,
                "capabilities": self._resolve_capabilities(payload, capabilities),
            },
        )
        return task_id

    def claim(
        self,
        lease_seconds: int = 60,
        capabilities: list[str] | None = None,
    ) -> Claimed | None:
        """先回收过期租约，再按文件名顺序领取；capabilities 非空时只领匹配任务。"""
        self._recover_expired()
        wanted: set[str] | None = set(capabilities) if capabilities is not None else None
        for path in sorted((self._root / "pending").glob("*.json")):
            if not self._matches_capabilities(path, wanted):
                continue
            task_id = path.stem
            lock = self._root / "locks" / task_id
            if not self._acquire(lock):
                continue
            try:
                data = _read_json(path)
                data["lease_until"] = self._clock() + lease_seconds
                _write_json(self._root / "claimed" / f"{task_id}.json", data)
                path.unlink(missing_ok=True)
            finally:
                with contextlib.suppress(OSError):
                    lock.rmdir()
            return Claimed(
                id=task_id,
                payload=cast(dict[str, object], data["payload"]),
                attempt=int(cast(int, data["attempt"])),
            )
        return None

    def renew(self, task_id: str, lease_seconds: int) -> None:
        path = self._root / "claimed" / f"{task_id}.json"
        if not path.is_file():
            raise NotFoundError("task", task_id)
        data = _read_json(path)
        data["lease_until"] = self._clock() + lease_seconds
        _write_json(path, data)

    def ack(self, task_id: str) -> None:
        path = self._root / "claimed" / f"{task_id}.json"
        if not path.is_file():
            raise NotFoundError("task", task_id)
        path.unlink()

    def nack(self, task_id: str) -> None:
        source = self._root / "claimed" / f"{task_id}.json"
        if not source.is_file():
            raise NotFoundError("task", task_id)
        data = _read_json(source)
        data["attempt"] = int(cast(int, data["attempt"])) + 1
        data.pop("lease_until", None)
        _write_json(self._root / "pending" / f"{task_id}.json", data)
        source.unlink()

    def stats(self) -> dict[str, int]:
        self._recover_expired()
        return {
            name: len(list((self._root / name).glob("*.json"))) for name in ("pending", "claimed")
        }

    @staticmethod
    def _resolve_capabilities(
        payload: dict[str, object], capabilities: list[str] | None
    ) -> list[str]:
        """显式参数优先；否则取 payload 里的 capabilities；都没有则空列表。"""
        if capabilities is not None:
            return list(capabilities)
        raw = payload.get("capabilities")
        if isinstance(raw, list):
            return [str(item) for item in raw]
        return []

    def _find_by_idempotency_key(self, key: str) -> str | None:
        """在 pending / claimed 中查找同幂等键的任务，返回其 id。"""
        for name in ("pending", "claimed"):
            for path in (self._root / name).glob("*.json"):
                data = _read_json(path)
                if str(data.get("idempotency_key")) == key:
                    return str(data["id"])
        return None

    @staticmethod
    def _matches_capabilities(path: Path, wanted: set[str] | None) -> bool:
        """wanted 为 None 表示不过滤；否则要求任务能力是 wanted 的子集。"""
        if wanted is None:
            return True
        data = _read_json(path)
        caps = data.get("capabilities")
        task_caps = cast(list[str], caps) if isinstance(caps, list) else []
        return set(task_caps) <= wanted

    def _acquire(self, lock: Path) -> bool:
        """独占建锁；崩溃遗留的旧锁超时后可由他人接管。"""
        for _ in range(2):
            try:
                lock.mkdir(exist_ok=False)
                return True
            except FileExistsError:
                pass
            except OSError:
                return False
            try:
                age = time.time() - lock.stat().st_mtime
            except FileNotFoundError:
                continue
            if age < self._stale_lock_seconds:
                return False
            try:
                lock.rmdir()
            except OSError:
                return False
        return False

    def _recover_expired(self) -> None:
        now = self._clock()
        for path in (self._root / "claimed").glob("*.json"):
            data = _read_json(path)
            lease_until = float(cast(float, data.get("lease_until", 0.0)))
            if lease_until > now:
                continue
            data.pop("lease_until", None)
            _write_json(self._root / "pending" / path.name, data)
            path.unlink(missing_ok=True)
