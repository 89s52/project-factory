"""评估与上岗支柱：评测集、上岗门槛、技能转正/回滚/拒绝，动作按 event 契约留痕。

设计要点（见 laws/02-framework.md：经验验证上岗、能力包解耦）：
- 智能体产出的技能（source=agent, status=candidate）必须过评测门槛才能转正为 active。
- 人写的技能（source=human）只读，本包不得自动修改其状态。
- 评测执行器由调用方注入（executor），本包不耦合任何 LLM 或运行时。
- 不 import 其他能力包；技能文件按 contracts/skill.schema.json 手检，事件按 event.schema。
"""

from __future__ import annotations

import json
import uuid
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from {{cookiecutter.project_slug}}.errors import ContractError

PROJECT_ROOT = Path(__file__).resolve().parents[3]
SKILLS_DIR = PROJECT_ROOT / "skills"
EVALS_DIR = PROJECT_ROOT / "evals" / "cases"
EVAL_LOG = PROJECT_ROOT / "logs" / "eval.log"

# skill 契约（contracts/skill.schema.json）的最小手检集合
SKILL_REQUIRED = {
    "name",
    "description",
    "when",
    "steps",
    "verify",
    "version",
    "status",
    "source",
    "created_at",
}
VALID_STATUS = {"candidate", "active", "rejected"}
VALID_SOURCE = {"human", "agent"}

DEFAULT_PASS_RATE = 0.8
REGRESSION_TOLERANCE = 0.0  # 回归：新版通过率不得低于旧版（容差 0）

Executor = Callable[[Any], Any]
Judge = Callable[[Any, Any], bool]


@dataclass
class CaseResult:
    case_id: str
    passed: bool
    actual: Any


@dataclass
class EvalResult:
    skill_name: str
    total: int
    passed: int
    pass_rate: float
    cases: list[CaseResult] = field(default_factory=list)


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def validate_skill(skill: dict) -> None:
    """校验技能符合 skill 契约，不合规抛 ContractError。"""
    missing = SKILL_REQUIRED - set(skill)
    if missing:
        raise ContractError(f"技能缺字段: {sorted(missing)}")
    if not isinstance(skill["steps"], list) or not skill["steps"]:
        raise ContractError("steps 必须是非空数组")
    if skill["status"] not in VALID_STATUS:
        raise ContractError(f"非法 status: {skill['status']}")
    if skill["source"] not in VALID_SOURCE:
        raise ContractError(f"非法 source: {skill['source']}")
    if not isinstance(skill["version"], int) or skill["version"] < 1:
        raise ContractError("version 必须是 >=1 的整数")


def skill_file(skill_name: str) -> Path:
    return SKILLS_DIR / f"{skill_name}.json"


def load_skill(skill_name: str) -> dict:
    """读取并校验技能文件；不存在抛 ContractError。"""
    path = skill_file(skill_name)
    if not path.is_file():
        raise ContractError(f"技能不存在: {skill_name}")
    skill = json.loads(path.read_text(encoding="utf-8"))
    validate_skill(skill)
    return skill


def save_skill(skill: dict) -> None:
    """校验后写回技能文件。"""
    validate_skill(skill)
    SKILLS_DIR.mkdir(parents=True, exist_ok=True)
    skill_file(skill["name"]).write_text(
        json.dumps(skill, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )


def cases_file(skill_name: str) -> Path:
    return EVALS_DIR / f"{skill_name}.jsonl"


def load_cases(skill_name: str) -> list[dict]:
    """加载某技能的评测集（JSONL，每行 {id, input, expected}）；无文件返回空。"""
    path = cases_file(skill_name)
    if not path.is_file():
        return []
    rows: list[dict] = []
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line:
            rows.append(json.loads(line))
    return rows


def default_judge(actual: Any, expected: Any) -> bool:
    return actual == expected


def run_eval(
    skill_name: str,
    cases: list[dict],
    executor: Executor,
    judge: Judge | None = None,
) -> EvalResult:
    """对一组评测用例跑执行器，返回汇总结果。纯函数，不碰文件。"""
    j = judge or default_judge
    case_results: list[CaseResult] = []
    passed = 0
    for case in cases:
        actual = executor(case.get("input"))
        ok = j(actual, case.get("expected"))
        if ok:
            passed += 1
        case_results.append(CaseResult(case_id=str(case.get("id", "")), passed=ok, actual=actual))
    total = len(cases)
    rate = passed / total if total else 0.0
    return EvalResult(
        skill_name=skill_name,
        total=total,
        passed=passed,
        pass_rate=rate,
        cases=case_results,
    )


def passes_gate(result: EvalResult, min_pass_rate: float = DEFAULT_PASS_RATE) -> bool:
    """是否达到上岗门槛：有用例且通过率 >= 阈值。"""
    if result.total == 0:
        return False
    return result.pass_rate >= min_pass_rate


def compare(
    baseline: EvalResult,
    current: EvalResult,
    tolerance: float = REGRESSION_TOLERANCE,
) -> bool:
    """回归判定：新版通过率不低于旧版（容忍容差）。"""
    return current.pass_rate >= baseline.pass_rate - tolerance


def _log_event(
    skill_name: str,
    action: str,
    result: EvalResult | None,
    actor: str,
    success: bool,
) -> None:
    payload: dict[str, Any] = {"skill": skill_name, "action": action}
    if result is not None:
        payload["pass_rate"] = result.pass_rate
        payload["passed"] = result.passed
        payload["total"] = result.total
    event = {
        "id": str(uuid.uuid4()),
        "timestamp": _now(),
        "session_id": "unknown",
        "type": "review",
        "actor": actor,
        "payload": payload,
        "success": success,
    }
    EVAL_LOG.parent.mkdir(parents=True, exist_ok=True)
    with EVAL_LOG.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(event, ensure_ascii=False) + "\n")


def promote(
    skill_name: str,
    result: EvalResult,
    actor: str = "agent",
    min_pass_rate: float = DEFAULT_PASS_RATE,
) -> bool:
    """技能转正：candidate → active。人写技能不可自动转正；必须过门槛。"""
    skill = load_skill(skill_name)
    if skill["source"] != "agent":
        raise ContractError(f"技能 {skill_name} 是人写的(source=human)，不得自动转正")
    if skill["status"] != "candidate":
        _log_event(skill_name, "promote_skipped", result, actor, success=False)
        return False
    if not passes_gate(result, min_pass_rate):
        _log_event(skill_name, "promote_denied", result, actor, success=False)
        return False
    skill["status"] = "active"
    skill["updated_at"] = _now()
    save_skill(skill)
    _log_event(skill_name, "promote", result, actor, success=True)
    return True


def rollback(skill_name: str, actor: str = "agent") -> bool:
    """回滚：active → candidate（下线但保留，可重新评测）。"""
    skill = load_skill(skill_name)
    if skill["status"] != "active":
        return False
    skill["status"] = "candidate"
    skill["updated_at"] = _now()
    save_skill(skill)
    _log_event(skill_name, "rollback", None, actor, success=True)
    return True


def reject(skill_name: str, actor: str = "agent") -> bool:
    """拒绝：candidate → rejected（废弃，不再召回）。"""
    skill = load_skill(skill_name)
    if skill["status"] != "candidate":
        return False
    skill["status"] = "rejected"
    skill["updated_at"] = _now()
    save_skill(skill)
    _log_event(skill_name, "reject", None, actor, success=True)
    return True


def subscribe(
    bus: Any,
    executor: Executor,
    actor: str = "agent",
    min_pass_rate: float = DEFAULT_PASS_RATE,
) -> None:
    """订阅 skill_patch(candidate)，跑评测后转正/拒绝，再发布 skill_patch(status)。

    无评测集（cases 为空）时 passes_gate 为 False → 不转正，保持"无评测不上岗"。
    bus duck-typed；本包不 import learning / context。
    """

    def _on_patch(event: dict[str, Any]) -> None:
        payload = event.get("payload") or {}
        if payload.get("status") != "candidate":
            return
        skill_name = str(payload.get("skill_name") or "")
        if not skill_name:
            return
        cases = load_cases(skill_name)
        result = run_eval(skill_name, cases, executor)
        if passes_gate(result, min_pass_rate):
            promote(skill_name, result, actor, min_pass_rate)
            new_status = "active"
        else:
            reject(skill_name, actor)
            new_status = "rejected"
        bus.publish(
            {
                "type": "skill_patch",
                "actor": actor,
                "success": True,
                "payload": {
                    "skill_name": skill_name,
                    "status": new_status,
                    "skill": payload.get("skill") or {},
                },
            }
        )

    bus.subscribe("skill_patch", _on_patch)
