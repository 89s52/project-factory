"""evaluation 能力包测试。"""

from __future__ import annotations

import json
from datetime import datetime, timezone

import pytest

from {{cookiecutter.project_slug}}.errors import ContractError
from {{cookiecutter.project_slug}}.evaluation import (
    EvalResult,
    compare,
    load_cases,
    load_skill,
    passes_gate,
    promote,
    reject,
    rollback,
    run_eval,
    save_skill,
    subscribe,
    validate_skill,
)


def _candidate_skill(name: str = "my-skill", source: str = "agent") -> dict:
    return {
        "name": name,
        "description": "一句话说明",
        "when": "触发条件",
        "steps": ["步骤一"],
        "verify": "怎么验证",
        "version": 1,
        "status": "candidate",
        "source": source,
        "created_at": datetime.now(timezone.utc).isoformat(),
    }


def _redirect(tmp_path) -> None:  # type: ignore[no-untyped-def]
    import {{cookiecutter.project_slug}}.evaluation.engine as mod

    mod.SKILLS_DIR = tmp_path
    mod.EVALS_DIR = tmp_path
    mod.EVAL_LOG = tmp_path / "eval.log"


def test_validate_skill_compliant() -> None:
    validate_skill(_candidate_skill())  # 不抛即合规


def test_validate_skill_missing_fields() -> None:
    with pytest.raises(ContractError):
        validate_skill({"name": "x"})


def test_validate_skill_bad_status() -> None:
    skill = _candidate_skill()
    skill["status"] = "weird"
    with pytest.raises(ContractError):
        validate_skill(skill)


def test_validate_skill_bad_version() -> None:
    skill = _candidate_skill()
    skill["version"] = 0
    with pytest.raises(ContractError):
        validate_skill(skill)


def test_load_cases_empty(tmp_path) -> None:  # type: ignore[no-untyped-def]
    _redirect(tmp_path)
    assert load_cases("nope") == []


def test_load_cases(tmp_path) -> None:  # type: ignore[no-untyped-def]
    _redirect(tmp_path)
    (tmp_path / "my-skill.jsonl").write_text(
        json.dumps({"id": "c1", "input": 2, "expected": 4})
        + "\n"
        + json.dumps({"id": "c2", "input": 3, "expected": 9})
        + "\n",
        encoding="utf-8",
    )
    cases = load_cases("my-skill")
    assert len(cases) == 2
    assert cases[0]["expected"] == 4


def test_run_eval_all_pass() -> None:
    cases = [
        {"id": "c1", "input": 2, "expected": 4},
        {"id": "c2", "input": 3, "expected": 9},
    ]
    result = run_eval("my-skill", cases, executor=lambda x: x * x)
    assert result.passed == 2
    assert result.total == 2
    assert result.pass_rate == 1.0
    assert all(c.passed for c in result.cases)


def test_run_eval_custom_judge() -> None:
    cases = [{"id": "c1", "input": "aB", "expected": "ab"}]
    result = run_eval("s", cases, executor=lambda x: x, judge=lambda a, e: a.lower() == e.lower())
    assert result.passed == 1


def test_run_eval_partial() -> None:
    cases = [
        {"id": "c1", "input": 1, "expected": 1},
        {"id": "c2", "input": 1, "expected": 2},
    ]
    result = run_eval("s", cases, executor=lambda x: x)
    assert result.passed == 1
    assert result.pass_rate == 0.5


def test_passes_gate() -> None:
    good = EvalResult(skill_name="s", total=10, passed=9, pass_rate=0.9)
    bad = EvalResult(skill_name="s", total=10, passed=7, pass_rate=0.7)
    empty = EvalResult(skill_name="s", total=0, passed=0, pass_rate=0.0)
    assert passes_gate(good) is True
    assert passes_gate(bad) is False
    assert passes_gate(empty) is False  # 零用例不得上岗


def test_compare_no_regression() -> None:
    base = EvalResult(skill_name="s", total=10, passed=9, pass_rate=0.9)
    curr = EvalResult(skill_name="s", total=10, passed=9, pass_rate=0.9)
    worse = EvalResult(skill_name="s", total=10, passed=5, pass_rate=0.5)
    assert compare(base, curr) is True
    assert compare(base, worse) is False


def test_promote_success(tmp_path) -> None:  # type: ignore[no-untyped-def]
    _redirect(tmp_path)
    save_skill(_candidate_skill())
    result = run_eval("my-skill", [{"id": "c1", "input": 1, "expected": 1}], executor=lambda x: x)
    assert promote("my-skill", result) is True
    assert load_skill("my-skill")["status"] == "active"
    log = (tmp_path / "eval.log").read_text(encoding="utf-8")
    assert '"action": "promote"' in log


def test_promote_blocks_human(tmp_path) -> None:  # type: ignore[no-untyped-def]
    _redirect(tmp_path)
    save_skill(_candidate_skill(source="human"))
    result = run_eval("my-skill", [{"id": "c1", "input": 1, "expected": 1}], executor=lambda x: x)
    with pytest.raises(ContractError):
        promote("my-skill", result)


def test_promote_denied_below_gate(tmp_path) -> None:  # type: ignore[no-untyped-def]
    _redirect(tmp_path)
    save_skill(_candidate_skill())
    result = run_eval("my-skill", [{"id": "c1", "input": 1, "expected": 999}], executor=lambda x: x)
    assert promote("my-skill", result) is False
    assert load_skill("my-skill")["status"] == "candidate"  # 未转正
    log = (tmp_path / "eval.log").read_text(encoding="utf-8")
    assert '"action": "promote_denied"' in log


def test_promote_skips_non_candidate(tmp_path) -> None:  # type: ignore[no-untyped-def]
    _redirect(tmp_path)
    skill = _candidate_skill()
    skill["status"] = "active"
    save_skill(skill)
    result = run_eval("my-skill", [{"id": "c1", "input": 1, "expected": 1}], executor=lambda x: x)
    assert promote("my-skill", result) is False


def test_rollback(tmp_path) -> None:  # type: ignore[no-untyped-def]
    _redirect(tmp_path)
    skill = _candidate_skill()
    skill["status"] = "active"
    save_skill(skill)
    assert rollback("my-skill") is True
    assert load_skill("my-skill")["status"] == "candidate"
    assert rollback("my-skill") is False  # 已是 candidate，不能再回滚


def test_reject(tmp_path) -> None:  # type: ignore[no-untyped-def]
    _redirect(tmp_path)
    save_skill(_candidate_skill())
    assert reject("my-skill") is True
    assert load_skill("my-skill")["status"] == "rejected"


def test_load_skill_missing(tmp_path) -> None:  # type: ignore[no-untyped-def]
    _redirect(tmp_path)
    with pytest.raises(ContractError):
        load_skill("ghost")


def test_subscribe_promotes_candidate(tmp_path) -> None:  # type: ignore[no-untyped-def]
    from {{cookiecutter.project_slug}}.events import EventBus

    _redirect(tmp_path)
    save_skill(_candidate_skill())
    (tmp_path / "my-skill.jsonl").write_text(
        json.dumps({"id": "c1", "input": 1, "expected": 1}) + "\n", encoding="utf-8"
    )
    bus = EventBus()
    subscribe(bus, executor=lambda x: x)
    bus.publish(
        {
            "type": "skill_patch",
            "actor": "agent",
            "payload": {
                "skill_name": "my-skill",
                "status": "candidate",
                "skill": _candidate_skill(),
            },
        }
    )
    assert load_skill("my-skill")["status"] == "active"
