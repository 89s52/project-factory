"""技能召回：订阅 skill_patch(active) 事件，存入注册表，构建上下文时注入窗口。

不 import learning/evaluation（包间零依赖）；技能内容来自事件 payload，
不读 skills/ 目录。符合 laws/02-framework.md 能力包解耦原则：包间只靠事件 / 契约通信。
"""

from __future__ import annotations

from typing import Any

from .window import ContextWindow


class SkillRegistry:
    """收集已转正（active）的技能，按需注入 ContextWindow。"""

    def __init__(self) -> None:
        self.active: dict[str, dict[str, Any]] = {}

    def subscribe(self, bus: Any) -> None:
        """订阅 skill_patch 事件，仅收录 status=active 的技能。"""

        def _on_patch(event: dict[str, Any]) -> None:
            payload = event.get("payload") or {}
            if payload.get("status") != "active":
                return
            skill = payload.get("skill") or {}
            name = str(skill.get("name") or payload.get("skill_name") or "")
            if name:
                self.active[name] = skill

        bus.subscribe("skill_patch", _on_patch)

    def inject(self, window: ContextWindow, priority: int = 5) -> int:
        """把所有 active 技能注入窗口，返回注入条数。"""
        count = 0
        for skill in self.active.values():
            steps = skill.get("steps") or []
            text = (
                f"技能《{skill.get('name', '?')}》："
                f"{skill.get('when', '')} → "
                f"{'; '.join(str(s) for s in steps)}"
            )
            window.append("skill", text, priority=priority)
            count += 1
        return count
