"""宿主装配层（组合根 / Composition Root）：把内核 + 能力包粘成可直接运行的服务。

这是全项目**唯一**允许 import 多个能力包的地方（能力包间解耦的例外）。
内核保持纯、不掺业务运行时；运行时装配集中在此：

  Context → PluginLoader（禁用持久化 + 服务重放 + 保护插件）
  → 能力总账校验（contracts/capabilities.toml，未登记 fail-fast）
  → 按依赖拓扑装配能力包
  → 可选注入持久化事件总线（observability）→ 可选接 fastapi / worker

没装任何能力包的纯库项目调用 ``bootstrap()`` 也安全：connected 为空，不报错。
"""

from __future__ import annotations

import importlib
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from .kernel import Context, PluginLoader
from .kernel.capabilities import load_registry


@dataclass
class Runtime:
    """装配结果：内核 ctx + 加载器 + 各包接入状态 + 可选运行时组件。"""

    ctx: Context
    loader: PluginLoader
    connected: dict[str, bool] = field(default_factory=dict)
    api: Any = None  # FastAPI app（装了 fastapi 包时由 create_api 填充）


def _project_root() -> Path:
    """app.py 位于 src/<slug>/app.py，项目根是上两级目录。"""
    return Path(__file__).resolve().parents[2]


def bootstrap(
    state_dir: str | Path | None = None,
    bus: Any = None,
    plugin_root: str | Path | None = None,
    registry: set[str] | None = None,
    core_services: list[Callable[[Context], None]] | None = None,
    fail_on_unregistered: bool = True,
) -> Runtime:
    """装配宿主运行时，返回 :class:`Runtime`。

    参数：
      state_dir   禁用清单持久化目录；None 时默认 ``<项目根>/.data``。传 ``None`` 之外
                  的显式空路径场景用 ``state_dir=""`` 不支持——要内存模式请自行传一个
                  不写盘的目录或在 loader 层控制（此处默认给持久化目录，生产需要）。
      bus         注入的事件总线（如 observability.FileAuditBus）；None 用内核默认内存总线。
      plugin_root 扫描 manifest.toml 的根；默认当前包目录（src/<slug>）。
      registry    能力总账；None 时从 ``<项目根>/contracts/capabilities.toml`` 自动加载。
      core_services 内核基础设施服务注册器列表，通过 ``register_core_service`` 登记，
                  ctx 重建（reload）后由 loader.setup 自动重放，不丢。
      fail_on_unregistered 发现未登记的 provides 时是否抛 ValueError（True=fail-fast）。
    """
    root = _project_root()
    if state_dir is None:
        state_dir = root / ".data"
    if registry is None:
        registry = load_registry(root / "contracts" / "capabilities.toml")

    ctx = Context(bus=bus)
    loader = PluginLoader(state_dir=state_dir)

    # 登记内核基础设施服务：ctx 每次重建后 loader.setup 会重放，保证 reload 不丢
    for registrar in core_services or []:
        loader.register_core_service(registrar)

    src = Path(plugin_root) if plugin_root is not None else Path(__file__).resolve().parent
    loader.discover(src)

    errors = loader.validate_provides(registry)
    if errors and fail_on_unregistered:
        raise ValueError("能力名未登记，启动中止:\n  " + "\n  ".join(errors))

    connected = loader.setup(ctx)
    return Runtime(ctx=ctx, loader=loader, connected=connected)


def create_api(runtime: Runtime) -> Any:
    """取 fastapi app（装了 fastapi 包时）。没装返回 None。

    用 importlib 动态导入可选包，避免静态分析对未装包报错。
    用法（装了 fastapi 包）：``uvicorn <slug>.app:create_api --factory``
    """
    try:
        api = importlib.import_module(f"{__package__}.entrypoints.api")
    except ImportError:
        return None
    return getattr(api, "app", None)
