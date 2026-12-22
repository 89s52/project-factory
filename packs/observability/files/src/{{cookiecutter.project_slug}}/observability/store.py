"""可观测与审计支柱：汇聚 logs/*.log 事件、回放轨迹、统计指标。

只读消费者：不生产事件、不 import 其他能力包。事件按 contracts/event.schema.json 手检，
不合法行跳过（append-only，不修改原始日志）。
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

PROJECT_ROOT = Path(__file__).resolve().parents[3]
LOGS_DIR = PROJECT_ROOT / "logs"

EVENT_REQUIRED = {"id", "timestamp", "session_id", "type", "actor", "success"}
VALID_TYPES = {
    "agent_start",
    "agent_end",
    "tool_call",
    "tool_result",
    "memory_write",
    "memory_read",
    "skill_inject",
    "skill_patch",
    "signal",
    "review",
    "approval_grant",
    "approval_deny",
    "task_claim",
    "task_done",
    "task_fail",
}


@dataclass
class EventMetrics:
    total: int
    success_count: int
    success_rate: float
    by_type: dict[str, int] = field(default_factory=dict)


def validate_event(event: Any) -> bool:
    """事件是否符合 event 契约（必填字段 + type 枚举 + success 布尔）。"""
    if not isinstance(event, dict):
        return False
    if not EVENT_REQUIRED.issubset(event):
        return False
    if event["type"] not in VALID_TYPES:
        return False
    return isinstance(event["success"], bool)


def load_events(log_dir: Path | None = None) -> list[dict]:
    """读取日志目录下所有 *.log（JSONL），返回通过校验的事件列表，坏行跳过。"""
    directory = log_dir or LOGS_DIR
    if not directory.is_dir():
        return []
    events: list[dict] = []
    for path in sorted(directory.glob("*.log")):
        for line in path.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if not line:
                continue
            try:
                event = json.loads(line)
            except json.JSONDecodeError:
                continue
            if validate_event(event):
                events.append(event)
    return events


def _by_time(event: dict) -> str:
    return str(event.get("timestamp", ""))


def trace(events: list[dict], session_id: str) -> list[dict]:
    """按会话过滤并按时间排序，得到一条轨迹。"""
    return sorted(
        [e for e in events if e.get("session_id") == session_id],
        key=_by_time,
    )


def query(
    events: list[dict],
    event_type: str | None = None,
    actor: str | None = None,
    success: bool | None = None,
    since: str | None = None,
    until: str | None = None,
) -> list[dict]:
    """按条件过滤事件。since/until 是 ISO 时间字符串（含边界）。"""
    result: list[dict] = []
    for event in events:
        if event_type is not None and event.get("type") != event_type:
            continue
        if actor is not None and event.get("actor") != actor:
            continue
        if success is not None and event.get("success") != success:
            continue
        ts = str(event.get("timestamp", ""))
        if since is not None and ts < since:
            continue
        if until is not None and ts > until:
            continue
        result.append(event)
    return result


def metrics(events: list[dict]) -> EventMetrics:
    """统计事件总量、成功率、按类型计数。"""
    by_type: dict[str, int] = {}
    success_count = 0
    for event in events:
        t = str(event.get("type", "unknown"))
        by_type[t] = by_type.get(t, 0) + 1
        if event.get("success") is True:
            success_count += 1
    total = len(events)
    rate = success_count / total if total else 0.0
    return EventMetrics(
        total=total, success_count=success_count, success_rate=rate, by_type=by_type
    )


def replay(events: list[dict]) -> str:
    """把事件序列转成可读的审计文本（按时间排序）。"""
    lines: list[str] = []
    for event in sorted(events, key=_by_time):
        ts = event.get("timestamp", "")
        etype = event.get("type", "")
        actor = event.get("actor", "")
        ok = "OK" if event.get("success") else "FAIL"
        payload = event.get("payload")
        payload_text = f" {json.dumps(payload, ensure_ascii=False)}" if payload else ""
        lines.append(f"[{ts}] {etype} {actor} {ok}{payload_text}")
    return "\n".join(lines)
