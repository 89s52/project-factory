"""插件能力注册入口。"""

from __future__ import annotations

from . import __version__

CAPABILITY = "{{ cookiecutter.project_slug }}"


def register() -> dict[str, str]:
    """返回能力声明，供宿主加载器注册。"""
    return {"capability": CAPABILITY, "version": __version__}
