"""上下文与编排支柱：任务状态机、上下文窗口、模型路由、技能召回。"""

from typing import Any

from {{cookiecutter.project_slug}}.context.router import route
from {{cookiecutter.project_slug}}.context.skills import SkillRegistry
from {{cookiecutter.project_slug}}.context.task import Task, claim, complete, fail
from {{cookiecutter.project_slug}}.context.window import ContextWindow

__all__ = [
    "Task",
    "claim",
    "complete",
    "fail",
    "ContextWindow",
    "SkillRegistry",
    "route",
    "apply",
]


def apply(ctx: Any) -> None:
    """能力包入口：建 SkillRegistry 订阅 active 技能，并注册为 ctx 服务。"""
    from {{cookiecutter.project_slug}}.kernel import services

    registry = SkillRegistry()
    registry.subscribe(ctx.bus)
    ctx.service(services.SKILLS_REGISTRY, registry)
