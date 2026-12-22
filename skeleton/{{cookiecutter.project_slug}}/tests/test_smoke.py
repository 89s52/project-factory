"""冒烟测试：确认包可导入、入口可运行。"""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import pytest


def test_package_importable() -> None:
    import {{cookiecutter.project_slug}}

    assert {{cookiecutter.project_slug}}.__version__ == "0.1.0"


def test_cli_version() -> None:
    result = subprocess.run(
        [sys.executable, "-m", "{{cookiecutter.project_slug}}.cli", "--version"],
        check=True,
        capture_output=True,
        text=True,
    )
    assert result.stdout.strip() == "0.1.0"


def test_settings_default() -> None:
    from {{cookiecutter.project_slug}}.config import Settings

    assert Settings.from_env().debug is False


def test_project_root_has_agents_md() -> None:
    # 铁律入口必须存在（生成器注入）
    root = Path(__file__).resolve().parents[1]
    assert (root / "AGENTS.md").is_file()
    assert (root / "contracts").is_dir()


def test_errors_have_codes() -> None:
    from {{cookiecutter.project_slug}}.errors import AppError, ConfigError, ContractError

    assert ConfigError("x").code == "E001"
    assert ContractError("x").code == "E002"
    with pytest.raises(AppError):  # noqa: F821
        raise ConfigError("bad")


def test_cli_help_returns_zero() -> None:
    result = subprocess.run(
        [sys.executable, "-m", "{{cookiecutter.project_slug}}.cli", "--help"],
        check=True,
        capture_output=True,
        text=True,
    )
    assert result.returncode == 0
