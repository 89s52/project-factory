"""学习闭环接线：用 PluginLoader 声明式装配能力包。

宿主（骨架）只负责创建 Context + 启动加载器，不编排业务、不硬编码包名——
装了哪些能力包由 src 下的 manifest.toml 决定，加载器按依赖拓扑自动装配。
业务流转靠事件触发：task_fail → candidate → 转正 → 召回注入。

没装任何 manifest.toml 的项目，connected 为空，不报错（普通项目安全）。
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from .kernel import Context, PluginLoader, services


@dataclass
class Loop:
    """接线结果：总线 + 技能注册表 + 各包接入状态 + 内核 ctx（供取用服务）。"""

    bus: Any
    registry: Any = None  # context.SkillRegistry | None
    connected: dict[str, bool] = field(default_factory=dict)
    ctx: Context | None = None


def wire_up(
    bus: Any,
    executor: Any | None = None,
    actor: str = "agent",
) -> Loop:
    """扫描 src 下的 manifest.toml，按依赖拓扑装配能力包，返回 Loop。"""
    ctx = Context(bus=bus)
    ctx.service(services.ACTOR, actor)
    if executor is not None:
        ctx.service(services.EXECUTOR, executor)

    loader = PluginLoader()
    src_root = Path(__file__).resolve().parent
    loader.discover(src_root)
    connected = loader.setup(ctx)

    registry = ctx.inject(services.SKILLS_REGISTRY)
    return Loop(bus=bus, registry=registry, connected=connected, ctx=ctx)
