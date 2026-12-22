"""学习闭环接线：把 learning / evaluation / context 挂到事件总线上。

宿主（骨架）只负责接线，不编排业务——业务流转靠事件触发：
  task_fail / review → learning 产 candidate → skill_patch(candidate)
  → evaluation 评测转正 → skill_patch(active) → context 召回注入

用 importlib 动态探测可选包：没装的包自动跳过，普通项目不受影响；
动态导入也让 mypy 在缺包项目里不报静态解析错误。
"""

from __future__ import annotations

import importlib
from dataclasses import dataclass, field
from typing import Any


@dataclass
class Loop:
    """接线结果：总线 + 技能注册表（供构建上下文时注入）+ 各包接入状态。"""

    bus: Any
    registry: Any  # context.SkillRegistry | None
    connected: dict[str, bool] = field(default_factory=dict)


def wire_up(
    bus: Any,
    executor: Any | None = None,
    actor: str = "agent",
) -> Loop:
    """注册各能力包的事件订阅，返回 Loop。没装的包对应 connected=False。"""
    registry: Any = None
    connected: dict[str, bool] = {}
    pkg = __package__ or "{{cookiecutter.project_slug}}"

    for name in ("learning", "evaluation"):
        try:
            module = importlib.import_module(f"{pkg}.{name}")
        except ImportError:
            connected[name] = False
            continue
        if name == "learning":
            module.subscribe(bus, actor=actor)
        else:
            module.subscribe(bus, executor=executor or (lambda value: value), actor=actor)
        connected[name] = True

    try:
        skills_module = importlib.import_module(f"{pkg}.context.skills")
        registry = skills_module.SkillRegistry()
        registry.subscribe(bus)
        connected["context"] = True
    except ImportError:
        connected["context"] = False

    return Loop(bus=bus, registry=registry, connected=connected)
