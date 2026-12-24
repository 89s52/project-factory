"""宿主装配层（app.bootstrap）冒烟测试。"""

from __future__ import annotations

from pathlib import Path

import pytest

from {{cookiecutter.project_slug}}.app import Runtime, bootstrap


def test_bootstrap_returns_runtime_without_error() -> None:
    """任意项目（含已装能力包的）调用 bootstrap 都安全返回 Runtime，不抛错。"""
    rt = bootstrap()
    assert isinstance(rt, Runtime)
    assert rt.ctx is not None
    assert rt.loader is not None
    assert isinstance(rt.connected, dict)


def test_bootstrap_failfast_on_unregistered_provides(tmp_path: Path) -> None:
    """插件声明了未登记的 provides → 启动期 fail-fast 抛 ValueError。"""
    (tmp_path / "manifest.toml").write_text(
        'id = "bad"\nname = "坏包"\nversion = "1.0.0"\n'
        'entry_point = "bad:apply"\nprovides = ["bogus_cap"]\n',
        encoding="utf-8",
    )
    with pytest.raises(ValueError, match="bogus_cap"):
        bootstrap(
            state_dir=tmp_path / ".data",
            plugin_root=tmp_path,
            registry={"tasks", "queue"},
        )


def test_bootstrap_passes_when_provides_registered(tmp_path: Path) -> None:
    """provides 都在总账里 → 校验通过（entry_point 假也不影响，因为校验在 setup 前）。"""
    (tmp_path / "manifest.toml").write_text(
        'id = "ok"\nname = "好包"\nversion = "1.0.0"\n'
        'entry_point = "ok:apply"\nprovides = ["tasks"]\n',
        encoding="utf-8",
    )
    # fail_on_unregistered=False 时即便校验失败也不抛；这里 provides 合法本就通过
    rt = bootstrap(
        state_dir=tmp_path / ".data",
        plugin_root=tmp_path,
        registry={"tasks"},
    )
    assert isinstance(rt, Runtime)
