"""context 能力包测试。"""

from __future__ import annotations

import json

import pytest

from {{cookiecutter.project_slug}}.context import (
    ContextWindow,
    SkillRegistry,
    Task,
    claim,
    complete,
    fail,
    route,
)
from {{cookiecutter.project_slug}}.errors import ContractError


def _redirect_log(tmp_path) -> None:  # type: ignore[no-untyped-def]
    import {{cookiecutter.project_slug}}.context.task as taskmod

    taskmod.TASK_LOG = tmp_path / "tasks.log"


def test_claim_transitions_and_emits(tmp_path) -> None:  # type: ignore[no-untyped-def]
    _redirect_log(tmp_path)
    task = Task(id="t1", title="写报告")
    claim(task, "agent-a")
    assert task.status == "in_progress"
    assert task.actor == "agent-a"
    log = (tmp_path / "tasks.log").read_text(encoding="utf-8")
    event = json.loads(log.strip())
    assert event["type"] == "task_claim"
    assert event["success"] is True
    assert event["payload"]["task_id"] == "t1"


def test_complete_and_fail(tmp_path) -> None:  # type: ignore[no-untyped-def]
    _redirect_log(tmp_path)
    done = Task(id="t2", title="ok")
    claim(done, "a")
    complete(done, "a")
    assert done.status == "done"

    failed = Task(id="t3", title="bad")
    claim(failed, "a")
    fail(failed, "a")
    assert failed.status == "failed"
    log = (tmp_path / "tasks.log").read_text(encoding="utf-8")
    assert '"type": "task_done"' in log
    assert '"type": "task_fail"' in log


def test_fail_from_pending(tmp_path) -> None:  # type: ignore[no-untyped-def]
    _redirect_log(tmp_path)
    task = Task(id="t4", title="x")
    fail(task, "a")
    assert task.status == "failed"


def test_illegal_transition(tmp_path) -> None:  # type: ignore[no-untyped-def]
    _redirect_log(tmp_path)
    task = Task(id="t5", title="x")  # pending，未认领不能直接完成
    with pytest.raises(ContractError):
        complete(task, "a")


def test_terminal_state_blocks_transition(tmp_path) -> None:  # type: ignore[no-untyped-def]
    _redirect_log(tmp_path)
    task = Task(id="t6", title="x")
    claim(task, "a")
    complete(task, "a")
    with pytest.raises(ContractError):
        claim(task, "a")  # done 不能再认领


def test_window_append_and_render() -> None:
    win = ContextWindow(max_chars=1000)
    win.append("user", "你好")
    win.append("assistant", "你好，有什么可以帮你？")
    assert win.total_chars() > 0
    rendered = win.render()
    assert "user: 你好" in rendered
    assert "assistant: 你好" in rendered


def test_skill_registry_recalls_only_active() -> None:
    from {{cookiecutter.project_slug}}.events import EventBus

    bus = EventBus()
    registry = SkillRegistry()
    registry.subscribe(bus)
    active = {"name": "s1", "when": "遇到时", "steps": ["做 x"], "version": 1}
    bus.publish(
        {
            "type": "skill_patch",
            "actor": "agent",
            "payload": {"skill_name": "s1", "status": "active", "skill": active},
        }
    )
    bus.publish(
        {
            "type": "skill_patch",
            "actor": "agent",
            "payload": {
                "skill_name": "s2",
                "status": "candidate",
                "skill": {"name": "s2"},
            },
        }
    )
    assert "s1" in registry.active
    assert "s2" not in registry.active
    win = ContextWindow(max_chars=10000)
    assert registry.inject(win) == 1
    assert "s1" in win.render()


def test_window_fit_drops_low_priority_oldest() -> None:
    win = ContextWindow(max_chars=10)
    win.append("system", "0123456789", priority=1)  # 10 字符，满
    win.append("user", "AB", priority=0)  # 再加，总 12 > 10，丢弃最低优先级(0)最旧
    # 最低优先级是 user 的 AB(priority 0)，但它是最新的；fit 先丢 priority 0 里最旧的
    # items: [system(p1), user(p0)] → min priority 0 → pop user → 只剩 system
    texts = [i["text"] for i in win.items]
    assert texts == ["0123456789"]


def test_window_keeps_latest_when_oversized() -> None:
    win = ContextWindow(max_chars=2)
    win.append("user", "这是一条很长的内容")  # 单条超预算，但至少保留一条
    assert len(win.items) == 1


def test_route_hit_and_default() -> None:
    routes = {"code": "model-coder", "chat": "model-chat"}
    assert route("code", routes, "model-default") == "model-coder"
    assert route("unknown", routes, "model-default") == "model-default"
