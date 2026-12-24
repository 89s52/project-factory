"""缺省服务实现：能力未安装时的降级占位。

借鉴 stepcore runtime/caps.py（NullService）。系统照常启动，但一调用就抛清晰错误，
避免调用方拿到 ``None`` 后抛不友好的 ``AttributeError: 'NoneType' object ...``。

用法（调用方按需选择"启动不报错、调用时报清晰错"）::

    svc = ctx.inject("quote", NullService())
    svc.process(...)  # 未安装时抛 RuntimeError("能力未安装，调用 process 被拒绝")

与 :meth:`Context.inject` 的默认 ``None`` 行为并存：普通项目用 ``inject(name)`` 拿
``None`` 安全降级；需要明确报错的调用方传 ``NullService()`` 作 default，或直接用
:meth:`Context.require`（缺服务立即抛 ``RuntimeError``）。
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any, NoReturn


class NullService:
    """缺省实现：能力未安装时的降级。任何属性访问返回一个抛错函数。"""

    def __getattr__(self, name: str) -> Callable[..., Any]:
        def _missing(*args: object, **kwargs: object) -> NoReturn:
            raise RuntimeError(f"能力未安装，调用 {name} 被拒绝")

        return _missing
