"""constraint 能力包测试。"""

from __future__ import annotations

from {{cookiecutter.project_slug}}.constraint import is_allowed, load_whitelist


def test_whitelist_loads_nonempty() -> None:
    tools = load_whitelist()
    assert isinstance(tools, set)
    assert "read" in tools
    assert "write" in tools


def test_allowed_and_denied() -> None:
    assert is_allowed("read") is True
    assert is_allowed("definitely_not_a_tool_xyz") is False


def test_approve_records_log(tmp_path) -> None:  # type: ignore[no-untyped-def]
    import {{cookiecutter.project_slug}}.constraint.approval as mod

    # 重定向日志到临时目录，不污染项目
    mod.APPROVAL_LOG = tmp_path / "approval.log"
    assert mod.approve("read", actor="test") is True
    assert mod.approve("nope", actor="test") is False
    lines = mod.APPROVAL_LOG.read_text(encoding="utf-8").strip().splitlines()
    assert len(lines) == 2
    import json

    grant = json.loads(lines[0])
    assert grant["type"] == "approval_grant"
    assert grant["success"] is True
    deny = json.loads(lines[1])
    assert deny["type"] == "approval_deny"
    assert deny["success"] is False
