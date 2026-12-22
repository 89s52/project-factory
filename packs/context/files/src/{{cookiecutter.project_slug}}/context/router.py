"""模型路由：按任务类型从路由表选模型，未命中走默认。纯函数。"""

from __future__ import annotations


def route(task_type: str, routes: dict[str, str], default: str) -> str:
    """返回任务应使用的模型名。routes 命中则用，否则 default。"""
    return routes.get(task_type, default)
