"""插件契约测试（只用标准库，不引入 YAML 解析器）。"""

from pathlib import Path

from {{ cookiecutter.project_slug }}.plugin import CAPABILITY, register


def test_manifest_matches_id() -> None:
    """manifest 的 id 必须与能力名一致。"""
    text = Path("manifest.yaml").read_text(encoding="utf-8")
    assert f'id: "{CAPABILITY}"' in text


def test_register_returns_contract() -> None:
    """注册入口返回能力名与版本。"""
    result = register()
    assert result["capability"] == CAPABILITY
    assert result["version"]
