"""声明式插件加载器：扫描 manifest.toml → 校验 → 按依赖拓扑装配 → 生命周期管理。

借鉴 pm-bo runtime/loader.py（已生产验证的装配器），差异：
* 插件入口统一为 ``apply(ctx)``（对齐 DSH 模式），而非 ``register(runtime)``
* ``ctx`` 是纯内核 Context，不是业务 Runtime，更通用
* 保留"生产只 disable 不 remove"纪律：可回滚，不可强拆

manifest.toml 最小字段集::

    id = "learning"
    name = "学习闭环"
    version = "1.0.0"
    entry_point = "learning:apply"   # module:function，importlib 动态导入
    requires = ["context"]            # 依赖的插件 id，被依赖者先装配

装配顺序：按 requires 拓扑排序（借鉴 DSH "加载顺序无关，靠依赖关系"）；
依赖未发现的插件跳过并记 False（缺包降级，对齐现状 importlib 缺包跳过行为）。
"""

from __future__ import annotations

import importlib
import sys
import tomllib
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any


@dataclass
class Plugin:
    """一个已发现插件的元数据 + 生命周期状态。"""

    id: str
    name: str
    version: str
    entry_point: str
    requires: list[str] = field(default_factory=list)
    # discovered → setup → enabled / disabled / error
    state: str = "discovered"
    _cleanup: Callable[[], None] | None = None

    @classmethod
    def from_manifest(cls, path: Path) -> Plugin:
        data = tomllib.loads(path.read_text(encoding="utf-8"))
        required = ("id", "name", "version", "entry_point")
        missing = [k for k in required if k not in data]
        if missing:
            raise ValueError(f"manifest 缺字段 {missing}: {path}")
        return cls(
            id=str(data["id"]),
            name=str(data["name"]),
            version=str(data["version"]),
            entry_point=str(data["entry_point"]),
            requires=list(data.get("requires", [])),
        )


def _resolve_entry(entry_point: str) -> Callable[..., Any]:
    """解析 entry_point 'module:func' 为可调用对象。失败抛异常。"""
    try:
        mod_path, func = entry_point.rsplit(":", 1)
    except ValueError as exc:
        raise ValueError(f"entry_point 格式错误（应为 module:func）: {entry_point}") from exc
    mod = importlib.import_module(mod_path)
    fn = getattr(mod, func, None)
    if not callable(fn):
        raise ValueError(f"entry_point 不可调用: {entry_point}")
    return fn


class PluginLoader:
    """声明式插件加载器：discover → 拓扑 setup → enable / disable / remove。"""

    def __init__(self) -> None:
        self._plugins: dict[str, Plugin] = {}

    # ── 发现 ────────────────────────────────────────────────────
    def discover(self, root: str | Path) -> list[Plugin]:
        """递归扫描 root 下所有 manifest.toml，解析字段。返回发现的插件列表。"""
        root_path = Path(root).resolve()
        discovered: list[Plugin] = []
        for manifest in root_path.rglob("manifest.toml"):
            try:
                p = Plugin.from_manifest(manifest)
            except Exception as exc:  # noqa: BLE001  单个 manifest 非法不影响其余
                print(f"[plugin-loader] manifest 非法已跳过 {manifest}: {exc}", file=sys.stderr)
                continue
            self._plugins[p.id] = p
            discovered.append(p)
        return discovered

    # ── 拓扑排序 ────────────────────────────────────────────────
    def _topo_order(self, ids: list[str]) -> list[str]:
        """Kahn 拓扑排序：被依赖的先装。有环/缺依赖的追加末尾，由 setup 判定跳过。"""
        indeg: dict[str, int] = {pid: 0 for pid in ids}
        reverse: dict[str, list[str]] = {pid: [] for pid in ids}
        for pid in ids:
            for req in self._plugins[pid].requires:
                if req in indeg:
                    reverse[req].append(pid)
                    indeg[pid] += 1
        queue = [pid for pid in ids if indeg[pid] == 0]
        order: list[str] = []
        while queue:
            cur = queue.pop(0)
            order.append(cur)
            for nxt in reverse[cur]:
                indeg[nxt] -= 1
                if indeg[nxt] == 0:
                    queue.append(nxt)
        for pid in ids:  # 有环或缺失依赖的，补到末尾
            if pid not in order:
                order.append(pid)
        return order

    # ── 装配 ────────────────────────────────────────────────────
    def setup(self, ctx: Any, plugin_ids: list[str] | None = None) -> dict[str, bool]:
        """按 requires 拓扑排序，逐个调 apply(ctx)，返回 {plugin_id: 是否成功装配}。"""
        target = [pid for pid in (plugin_ids or list(self._plugins)) if pid in self._plugins]
        connected: dict[str, bool] = {}
        for pid in self._topo_order(target):
            p = self._plugins[pid]
            missing = [r for r in p.requires if not connected.get(r)]
            if missing:
                connected[pid] = False
                p.state = "error"
                continue
            try:
                apply_fn = _resolve_entry(p.entry_point)
            except Exception as exc:  # noqa: BLE001  缺包/导入失败 → 跳过降级
                print(f"[plugin-loader] 无法加载 {pid}: {exc}", file=sys.stderr)
                connected[pid] = False
                p.state = "error"
                continue

            def _invoke(
                c: Any,
                _apply: Callable[..., Any] = apply_fn,
                _plugin: Plugin = p,
            ) -> None:
                result = _apply(c)
                _plugin._cleanup = result if callable(result) else None

            try:
                ctx.mount(pid, _invoke)
                p.state = "enabled"
                connected[pid] = True
            except Exception as exc:  # noqa: BLE001  单个插件装配失败不中断其余
                print(f"[plugin-loader] 装配失败 {pid}: {exc}", file=sys.stderr)
                connected[pid] = False
                p.state = "error"
        return connected

    # ── 生命周期 ────────────────────────────────────────────────
    def disable(self, plugin_id: str) -> bool:
        """停用插件（生产允许，可回滚）：调 cleanup 撤销它做的事。"""
        p = self._plugins.get(plugin_id)
        if p is None or p.state not in ("enabled", "setup"):
            return False
        if p._cleanup is not None:
            try:
                p._cleanup()
            except Exception:  # noqa: BLE001  cleanup 抛错不中断状态流转
                pass
        p.state = "disabled"
        return True

    def enable(self, plugin_id: str, ctx: Any) -> bool:
        """重新启用已 disable 的插件（重跑 apply）。"""
        p = self._plugins.get(plugin_id)
        if p is None or p.state != "disabled":
            return False
        try:
            apply_fn = _resolve_entry(p.entry_point)
            result = apply_fn(ctx)
            p._cleanup = result if callable(result) else None
            p.state = "enabled"
            return True
        except Exception as exc:  # noqa: BLE001
            print(f"[plugin-loader] 重新启用失败 {plugin_id}: {exc}", file=sys.stderr)
            p.state = "error"
            return False

    def remove(self, plugin_id: str) -> bool:
        """完全移除插件（仅开发环境；生产禁用，只用 disable）。"""
        p = self._plugins.pop(plugin_id, None)
        if p is None:
            return False
        if p.state == "enabled" and p._cleanup is not None:
            try:
                p._cleanup()
            except Exception:  # noqa: BLE001
                pass
        return True

    # ── 查询 ────────────────────────────────────────────────────
    def enabled(self) -> list[str]:
        return [pid for pid, p in self._plugins.items() if p.state == "enabled"]

    def get(self, plugin_id: str) -> Plugin | None:
        return self._plugins.get(plugin_id)

    def all(self) -> list[Plugin]:
        return list(self._plugins.values())
