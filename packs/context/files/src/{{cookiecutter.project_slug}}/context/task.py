"""任务状态机：pending → in_progress → done/failed，转移按 event 契约留痕。"""

from __future__ import annotations

import json
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from {{cookiecutter.project_slug}}.errors import ContractError

PROJECT_ROOT = Path(__file__).resolve().parents[3]
TASK_LOG = PROJECT_ROOT / "logs" / "tasks.log"

VALID_STATUS = {"pending", "in_progress", "done", "failed"}
TRANSITIONS: dict[str, set[str]] = {
    "pending": {"in_progress", "failed"},
    "in_progress": {"done", "failed"},
    "done": set(),
    "failed": set(),
}


@dataclass
class Task:
    id: str
    title: str
    status: str = "pending"
    actor: str | None = None
    created_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    updated_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    payload: dict[str, Any] = field(default_factory=dict)


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _emit(event_type: str, task: Task, actor: str, success: bool) -> None:
    event = {
        "id": str(uuid.uuid4()),
        "timestamp": _now(),
        "session_id": task.payload.get("session_id", "unknown"),
        "type": event_type,
        "actor": actor,
        "payload": {"task_id": task.id, "title": task.title, "status": task.status},
        "success": success,
    }
    TASK_LOG.parent.mkdir(parents=True, exist_ok=True)
    with TASK_LOG.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(event, ensure_ascii=False) + "\n")


def _transition(task: Task, target: str, event_type: str, actor: str) -> Task:
    if task.status not in VALID_STATUS:
        raise ContractError(f"任务 {task.id} 非法状态: {task.status}")
    if target not in TRANSITIONS.get(task.status, set()):
        raise ContractError(f"任务 {task.id} 不允许 {task.status} → {target}")
    task.status = target
    task.actor = actor
    task.updated_at = _now()
    _emit(event_type, task, actor, success=(target != "failed"))
    return task


def claim(task: Task, actor: str) -> Task:
    """认领：pending → in_progress，发 task_claim 事件。"""
    return _transition(task, "in_progress", "task_claim", actor)


def complete(task: Task, actor: str) -> Task:
    """完成：in_progress → done，发 task_done 事件。"""
    return _transition(task, "done", "task_done", actor)


def fail(task: Task, actor: str) -> Task:
    """失败：pending/in_progress → failed，发 task_fail 事件。"""
    return _transition(task, "failed", "task_fail", actor)
