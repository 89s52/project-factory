"""上下文窗口：按字符预算管理上下文片段，溢出时按优先级 + 新旧丢弃。"""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class ContextWindow:
    max_chars: int
    items: list[dict] = field(default_factory=list)

    def append(self, role: str, text: str, priority: int = 0) -> None:
        """追加一条上下文，超预算时自动 fit。"""
        self.items.append({"role": role, "text": text, "priority": priority})
        self.fit()

    def total_chars(self) -> int:
        return sum(len(str(item.get("text", ""))) for item in self.items)

    def fit(self) -> None:
        """超预算时丢弃：优先级低的先丢，同优先级最旧的先丢；至少保留最新一条。"""
        while self.total_chars() > self.max_chars and len(self.items) > 1:
            min_priority = min(item.get("priority", 0) for item in self.items)
            idx = next(
                i for i, item in enumerate(self.items) if item.get("priority", 0) == min_priority
            )
            self.items.pop(idx)

    def render(self) -> str:
        return "\n".join(f"{item['role']}: {item['text']}" for item in self.items)
