"""评估与上岗支柱：评测集 + 上岗门槛 + 技能转正/回滚。"""

from typing import Any

from {{cookiecutter.project_slug}}.evaluation.engine import (
    CaseResult,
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

__all__ = [
    "CaseResult",
    "EvalResult",
    "compare",
    "load_cases",
    "load_skill",
    "passes_gate",
    "promote",
    "reject",
    "rollback",
    "run_eval",
    "save_skill",
    "subscribe",
    "validate_skill",
    "apply",
]


def apply(ctx: Any) -> None:
    """能力包入口：订阅 skill_patch(candidate)，跑评测后转正/拒绝。

    executor / actor 从 ctx 服务取，缺省 executor 为恒等函数。
    """
    from {{cookiecutter.project_slug}}.kernel import services

    executor = ctx.inject(services.EXECUTOR)
    if executor is None:

        def _identity(value: Any) -> Any:
            return value

        executor = _identity
    subscribe(ctx.bus, executor=executor, actor=ctx.inject(services.ACTOR, "agent"))
