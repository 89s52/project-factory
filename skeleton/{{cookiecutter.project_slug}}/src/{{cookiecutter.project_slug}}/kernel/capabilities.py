"""能力注册表：静态总账加载 + manifest 能力名校验。

契约来源：contracts/capabilities.toml（能力名唯一注册表，清单非 schema）。
插件 manifest.toml 的 ``provides`` 只能声明本表已登记的能力名，
启动期由 ``validate_manifest`` 拦截未登记名字（接线由 PluginLoader 收口）。
注意：``requires`` 存的是插件 id（用于拓扑排序），不是能力名，不在此校验。

向后兼容：capabilities.toml 不存在时，``load_registry`` 返回空 set，
``validate_manifest`` 放行（不强制），避免未迁移项目启动失败。

零第三方依赖：仅用 3.11 标准库 ``tomllib``。
"""

from __future__ import annotations

import tomllib
from pathlib import Path


def load_registry(path: Path) -> set[str]:
    """读取 capabilities.toml，汇总所有分组下的能力名为 set。

    - 文件不存在或可读内容为空 → 返回空 set（向后兼容，不强制）。
    - 兼容 list 形式：每个顶层分组键的值是字符串列表；非 list 值忽略。
    """
    p = Path(path)
    if not p.exists():
        return set()
    data = tomllib.loads(p.read_text(encoding="utf-8"))
    names: set[str] = set()
    for value in data.values():
        if isinstance(value, list):
            for item in value:
                if isinstance(item, str):
                    names.add(item)
    return names


def validate_manifest(manifest: dict, registry: set[str]) -> list[str]:
    """校验 manifest 的 ``provides`` 里每个能力名都在 registry 中。

    返回错误信息列表；空列表 = 通过。
    - registry 为空（无总账文件）→ 放行，不报错（向后兼容）。
    - provides 不是 list → 跳过（不报错）。
    - 只校验 provides：requires 存的是插件 id（拓扑排序用），不是能力名。
    - 错误信息明确："manifest 声明了未登记的能力名: <name>"。
    """
    if not registry:
        return []
    errors: list[str] = []
    values = manifest.get("provides")
    if isinstance(values, list):
        for name in values:
            if isinstance(name, str) and name not in registry:
                errors.append(f"manifest 声明了未登记的能力名: {name}")
    return errors
