"""上下文与编排支柱：任务状态机、上下文窗口、模型路由、技能召回。"""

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
]
