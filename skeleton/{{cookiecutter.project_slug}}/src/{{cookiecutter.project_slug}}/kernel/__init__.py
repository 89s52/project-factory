"""统一极简内核：Context（包间通信）+ PluginLoader（声明式装配）+ 服务名常量。

生成的每个项目都自带此内核。能力包通过 Context 协作，不互相 import（红线见 laws/02-framework.md）。
"""

from __future__ import annotations

from . import services
from .context import Context
from .loader import Plugin, PluginLoader

__all__ = ["Context", "Plugin", "PluginLoader", "services"]
