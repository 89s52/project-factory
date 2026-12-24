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
import json
import os
import sys
import threading
import time
import tomllib
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from .capabilities import validate_manifest


@dataclass
class Plugin:
    """一个已发现插件的元数据 + 生命周期状态。"""

    id: str
    name: str
    version: str
    entry_point: str
    requires: list[str] = field(default_factory=list)
    # 声明提供的能力名：须在 contracts/capabilities.toml 总账中登记，启动期校验
    provides: list[str] = field(default_factory=list)
    # discovered → setup → enabled / disabled / error
    state: str = "discovered"
    # 保护插件：manifest.toml 声明 protected = true，disable 被拒（核心能力硬护栏）
    protected: bool = False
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
            provides=list(data.get("provides", [])),
            protected=bool(data.get("protected", False)),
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


def _atomic_write_text(path: Path, text: str, retries: int = 5) -> None:
    """原子写：先写 .tmp 再 os.replace，任何时刻读到的都是完整文件。

    借鉴 pm-kernel store.atomic_write：临时文件名带 pid/tid（多线程同写不互踩）；
    Windows 读者短暂锁目标文件会让 replace 报 PermissionError，退避重试。
    """
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.parent / f".{path.name}.{os.getpid()}.{threading.get_ident()}.tmp"
    tmp.write_text(text, encoding="utf-8")
    for attempt in range(retries):
        try:
            os.replace(tmp, path)
            return
        except PermissionError:
            if attempt == retries - 1:
                raise
            time.sleep(0.05 * (attempt + 1))


class PluginLoader:
    """声明式插件加载器：discover → 拓扑 setup → enable / disable / remove。"""

    def __init__(self, state_dir: str | Path | None = None) -> None:
        self._plugins: dict[str, Plugin] = {}
        # 禁用清单持久化目录：None = 内存模式（不落盘，测试兼容 / 无状态部署）
        self._state_dir: Path | None = Path(state_dir) if state_dir is not None else None
        # 内核基础设施服务注册器：setup(ctx) 每次可能收到重建的 ctx，开头重放保证不丢
        self._core_registrars: list[Callable[[Any], None]] = []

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

    # ── 内核服务重放 ────────────────────────────────────────────
    def register_core_service(self, registrar: Callable[[Any], None]) -> None:
        """登记内核基础设施服务注册器（registrar: Callable[[Context], None]）。

        pf 的 loader 不持有 ctx（ctx 由 setup 传入，可能每次重建），所以这里只存列表；
        每次 setup(ctx) 开头重放所有 registrar，保证 ctx 重建后内核服务不丢
        （借鉴 stepcore loader.register_core_service）。
        """
        self._core_registrars.append(registrar)

    # ── 能力名启动期校验 ────────────────────────────────────────
    def validate_provides(self, registry: set[str]) -> list[str]:
        """校验所有已发现插件声明的 provides 都在能力总账 registry 中。

        返回错误信息列表（空 = 全部通过）。registry 为空时放行（向后兼容）。
        由宿主装配层在 setup 前调用，未登记能力名应 fail-fast。
        """
        if not registry:
            return []
        errors: list[str] = []
        for p in self._plugins.values():
            for err in validate_manifest({"provides": p.provides}, registry):
                errors.append(f"[{p.id}] {err}")
        return errors

    # ── 禁用状态持久化 ──────────────────────────────────────────
    def _disabled_file(self) -> Path:
        """持久化禁用清单路径：<state_dir>/disabled_plugins.json。"""
        if self._state_dir is None:
            raise RuntimeError("state_dir 未配置，禁用状态不会持久化")
        return self._state_dir / "disabled_plugins.json"

    def _read_disabled(self) -> set[str]:
        """读持久化禁用清单。state_dir 为 None 或文件不存在/损坏时返回空集。"""
        if self._state_dir is None:
            return set()
        f = self._disabled_file()
        if not f.exists():
            return set()
        try:
            return {str(n) for n in json.loads(f.read_text(encoding="utf-8"))}
        except Exception:  # noqa: BLE001  文件损坏视为空，不阻塞启动
            return set()

    def _apply_disabled(self) -> None:
        """把持久化禁用清单同步到 Plugin.state（setup 装插件前调用）。"""
        for name in self._read_disabled():
            p = self._plugins.get(name)
            if p is not None:
                p.state = "disabled"

    def persist_disable(self, name: str) -> list[str]:
        """把插件名追加到持久化禁用清单（原子写）。state_dir 为 None 时跳过。"""
        if self._state_dir is None:
            return []
        names = self._read_disabled()
        names.add(name)
        _atomic_write_text(
            self._disabled_file(),
            json.dumps(sorted(names), ensure_ascii=False, indent=2),
        )
        return sorted(names)

    def persist_enable(self, name: str) -> list[str]:
        """从持久化禁用清单移除插件名（空则删文件）。state_dir 为 None 时跳过。"""
        if self._state_dir is None:
            return []
        names = self._read_disabled() - {name}
        f = self._disabled_file()
        if names:
            _atomic_write_text(
                f,
                json.dumps(sorted(names), ensure_ascii=False, indent=2),
            )
        elif f.exists():
            f.unlink()
        return sorted(names)

    # ── 装配 ────────────────────────────────────────────────────
    def setup(self, ctx: Any, plugin_ids: list[str] | None = None) -> dict[str, bool]:
        """按 requires 拓扑排序，逐个调 apply(ctx)，返回 {plugin_id: 是否成功装配}。"""
        # ctx 每次由外部传入（可能重建）：先重放内核基础设施服务，再同步持久化禁用清单
        for r in self._core_registrars:
            r(ctx)
        self._apply_disabled()
        target = [pid for pid in (plugin_ids or list(self._plugins)) if pid in self._plugins]
        connected: dict[str, bool] = {}
        for pid in self._topo_order(target):
            p = self._plugins[pid]
            if p.state == "disabled":
                connected[pid] = False
                continue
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
        """停用插件（生产允许，可回滚）：调 cleanup 撤销它做的事。

        保护插件（manifest protected=true）拒绝禁用；成功后持久化到 state_dir。
        """
        p = self._plugins.get(plugin_id)
        if p is None or p.state not in ("enabled", "setup"):
            return False
        if p.protected:
            print(f"[plugin-loader] 拒绝禁用保护插件: {plugin_id}", file=sys.stderr)
            return False
        if p._cleanup is not None:
            try:
                p._cleanup()
            except Exception:  # noqa: BLE001  cleanup 抛错不中断状态流转
                pass
        p.state = "disabled"
        self.persist_disable(plugin_id)
        return True

    def enable(self, plugin_id: str, ctx: Any) -> bool:
        """重新启用已 disable 的插件（重跑 apply）。成功后从持久化禁用清单移除。"""
        p = self._plugins.get(plugin_id)
        if p is None or p.state != "disabled":
            return False
        try:
            apply_fn = _resolve_entry(p.entry_point)
            result = apply_fn(ctx)
            p._cleanup = result if callable(result) else None
            p.state = "enabled"
            self.persist_enable(plugin_id)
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
