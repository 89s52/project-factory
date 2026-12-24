"""统一内核 Context —— 能力包之间唯一的通信通道。

硬规则（对齐 laws/02-framework.md 能力包解耦）：能力包之间不许互相 import / 调函数，
只通过 Context 三条路协作：
  1) ctx.service(name, impl) / ctx.inject(name, default)   提供 / 取用服务
  2) ctx.emit(...) / ctx.on(...)                            发 / 听事件
  3) contracts/ 数据契约                                    事件 payload 结构约定

所有注册可撤销：插件卸载时，它注册的服务、监听、副作用按注册逆序自动撤销，不留残留
（借鉴 metaproto runtime/context.py；可逆 effect 思想来自 DSH / Cordis）。

内部组合骨架 EventBus（不替换），保持 .events / of_type 全兼容；事件异常隔离在 bus 层。
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from ..events import EventBus


class Context:
    """能力包间唯一通信通道：服务注册表 + 异常隔离事件 + 可逆注册生命周期。"""

    def __init__(self, bus: EventBus | None = None) -> None:
        self._bus = bus if bus is not None else EventBus()
        self._services: dict[str, Any] = {}
        self._disposers: list[Callable[[], None]] = []
        self._mounted: dict[str, list[Callable[[], None]]] = {}

    # ── 服务注册表 ──────────────────────────────────────────────
    def service(self, name: str, impl: Any) -> Callable[[], None]:
        """注册服务，返回撤销函数（借鉴 metaproto context.py:32-40）。重复注册覆盖。"""
        self._services[name] = impl

        def dispose() -> None:
            if self._services.get(name) is impl:
                self._services.pop(name, None)

        return self._record(dispose)

    def inject(self, name: str, default: Any = None) -> Any:
        """取用服务，缺返回 default（借鉴 metaproto context.py:42-44，降级不抛错）。"""
        return self._services.get(name, default)

    def resolve(self, name: str) -> Any:
        """取用服务，缺则抛 KeyError（兼容 pde_engine / pm-kernel 的 resolve 习惯）。"""
        if name not in self._services:
            raise KeyError(f"未注册的服务: {name}")
        return self._services[name]

    def require(self, name: str) -> Any:
        """取用服务，缺则抛 RuntimeError（比 resolve 的 KeyError 更友好）。

        明确告诉调用方该装哪个能力，避免拿到 ``None`` 后在远处抛 AttributeError。
        ``inject`` 仍保留默认 ``None`` 的宽松降级（向后兼容），调用方按需选择：
        能缺省跑用 ``inject``，必须有才继续用 ``require``。
        """
        if name not in self._services:
            raise RuntimeError(f"服务未注册: {name}")
        return self._services[name]

    def has(self, name: str) -> bool:
        return name in self._services

    def services(self) -> list[str]:
        return sorted(self._services)

    # ── 事件（委托 EventBus）────────────────────────────────────
    def on(self, event: str, handler: Callable[[dict[str, Any]], None]) -> Callable[[], None]:
        """订阅事件，返回撤销函数（借鉴 metaproto context.py:53-60）。"""
        dispose = self._bus.subscribe(event, handler)
        return self._record(dispose)

    def emit(self, event: str | dict[str, Any], **payload: Any) -> dict[str, Any]:
        """广播事件，返回补全后的事件（兼容现有 EventBus）。

        传 str 时构造 ``{"type": event, **payload}``；传 dict 时以它为基底再叠加 payload。
        单个 handler 抛错不影响其他（异常隔离在 EventBus.publish 内）。
        """
        if isinstance(event, dict):
            evt = dict(event)
            evt.update(payload)
        else:
            evt = {"type": event, **payload}
        return self._bus.publish(evt)

    def of_type(self, event_type: str) -> list[dict[str, Any]]:
        return self._bus.of_type(event_type)

    @property
    def events(self) -> list[dict[str, Any]]:
        return self._bus.events

    @property
    def bus(self) -> EventBus:
        return self._bus

    # ── 可逆注册与生命周期 ─────────────────────────────────────
    def effect(self, disposer: Callable[[], None]) -> Callable[[], None]:
        """登记一个清理动作，插件卸载时执行（借鉴 metaproto context.py:85-87）。"""
        return self._record(disposer)

    def _record(self, disposer: Callable[[], None]) -> Callable[[], None]:
        self._disposers.append(disposer)
        return disposer

    def mount(
        self,
        plugin_id: str,
        setup: Callable[[Context], None] | None = None,
    ) -> Context:
        """挂载插件：记录它注册的一切，卸载时可原样撤销（借鉴 metaproto context.py:93-99）。"""
        start = len(self._disposers)
        if setup is not None:
            setup(self)
        self._mounted[plugin_id] = self._disposers[start:]
        return self

    def unmount(self, plugin_id: str) -> int:
        """卸载插件：逆序撤销它注册的一切，返回撤销项数（借鉴 metaproto context.py:101-114）。"""
        disposers = self._mounted.pop(plugin_id, [])
        n = 0
        for d in reversed(disposers):
            try:
                d()
                n += 1
            except Exception:  # noqa: BLE001  撤销动作自身抛错不应中断其余清理
                continue
        keep = [d for d in self._disposers if d not in disposers]
        self._disposers = keep
        return n

    def mounted(self) -> list[str]:
        return sorted(self._mounted)

    def reset(self) -> None:
        """清空全部（测试隔离用，借鉴 metaproto context.py:119）。"""
        for plugin in list(self._mounted):
            self.unmount(plugin)
        self._services.clear()
        self._bus.reset()  # 清空订阅 + append-only 事件列表
        self._disposers.clear()
