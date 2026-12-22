"""学习闭环端到端测试：task_fail → candidate → 转正 → 召回注入。

端到端用例仅在装了 learning/evaluation/context 时运行（skipif 保护）；
wire_up 的空跑路径所有项目都跑，保证普通项目不失败。
"""

from __future__ import annotations

import json

import pytest

from {{cookiecutter.project_slug}}.events import EventBus
from {{cookiecutter.project_slug}}.loop import Loop, wire_up


def _has_agent_packs() -> bool:
    try:
        import {{cookiecutter.project_slug}}.context  # noqa: F401
        import {{cookiecutter.project_slug}}.evaluation  # noqa: F401
        import {{cookiecutter.project_slug}}.learning  # noqa: F401
    except ImportError:
        return False
    return True


requires_packs = pytest.mark.skipif(
    not _has_agent_packs(), reason="需要 learning/evaluation/context 能力包"
)


def _redirect(tmp_path) -> None:  # type: ignore[no-untyped-def]
    import {{cookiecutter.project_slug}}.evaluation.engine as ev
    import {{cookiecutter.project_slug}}.learning.store as ln

    ln.SKILLS_DIR = tmp_path
    ev.SKILLS_DIR = tmp_path
    ev.EVALS_DIR = tmp_path
    ev.EVAL_LOG = tmp_path / "eval.log"


def _write_cases(tmp_path, name: str, expected: str) -> None:  # type: ignore[no-untyped-def]
    case = {"id": "c1", "input": "anything", "expected": expected}
    (tmp_path / f"{name}.jsonl").write_text(json.dumps(case) + "\n", encoding="utf-8")


def test_wire_up_does_not_raise_without_packs() -> None:
    bus = EventBus()
    loop = wire_up(bus)
    assert isinstance(loop, Loop)
    assert isinstance(loop.connected, dict)


@requires_packs
def test_full_loop_promotes_and_injects(tmp_path) -> None:  # type: ignore[no-untyped-def]
    from {{cookiecutter.project_slug}}.context import ContextWindow

    _redirect(tmp_path)
    _write_cases(tmp_path, "invoice-finance", expected="财务归类")

    bus = EventBus(session_id="s1")
    loop = wire_up(bus, executor=lambda x: "财务归类", actor="tester")
    assert loop.connected == {"learning": True, "evaluation": True, "context": True}

    bus.publish(
        {
            "type": "task_fail",
            "actor": "agent",
            "success": False,
            "payload": {"lesson": "带发票或金额的邮件归财务", "skill_name": "invoice-finance"},
        }
    )

    skill = json.loads((tmp_path / "invoice-finance.json").read_text(encoding="utf-8"))
    assert skill["status"] == "active"

    patches = bus.of_type("skill_patch")
    assert len(patches) == 2
    assert patches[0]["payload"]["status"] == "candidate"
    assert patches[1]["payload"]["status"] == "active"

    assert loop.registry is not None
    window = ContextWindow(max_chars=10000)
    assert loop.registry.inject(window) == 1
    assert "invoice-finance" in window.render()


@requires_packs
def test_loop_rejects_when_no_cases(tmp_path) -> None:  # type: ignore[no-untyped-def]
    _redirect(tmp_path)

    bus = EventBus()
    wire_up(bus, executor=lambda x: "x")
    bus.publish(
        {
            "type": "task_fail",
            "actor": "agent",
            "success": False,
            "payload": {"lesson": "x", "skill_name": "no-cases-skill"},
        }
    )
    skill = json.loads((tmp_path / "no-cases-skill.json").read_text(encoding="utf-8"))
    assert skill["status"] == "rejected"
    assert bus.of_type("skill_patch")[-1]["payload"]["status"] == "rejected"
