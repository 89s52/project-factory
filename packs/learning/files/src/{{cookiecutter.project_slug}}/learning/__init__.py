"""沉淀与进化支柱：把复盘和失败事件沉淀成 candidate 技能。"""

from typing import Any

from {{cookiecutter.project_slug}}.learning.store import (
    LEARN_TRIGGERS,
    SKILLS_DIR,
    candidate_from_event,
    learn,
    load_skills,
    save_skill,
    skill_file,
    slugify,
    subscribe,
    validate_skill,
)

__all__ = [
    "LEARN_TRIGGERS",
    "SKILLS_DIR",
    "candidate_from_event",
    "learn",
    "load_skills",
    "save_skill",
    "skill_file",
    "slugify",
    "subscribe",
    "validate_skill",
    "apply",
]


def apply(ctx: Any) -> None:
    """能力包入口（对齐 DSH apply 模式）：把订阅挂到内核事件总线。

    通过 ctx 取服务（ACTOR），不直接接收参数；包间零 import，只靠 ctx 通信。
    """
    from {{cookiecutter.project_slug}}.kernel import services

    subscribe(ctx.bus, actor=ctx.inject(services.ACTOR, "agent"))
