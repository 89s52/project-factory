"""memory 能力包测试。"""

from __future__ import annotations

import pytest

from {{cookiecutter.project_slug}}.errors import ContractError
from {{cookiecutter.project_slug}}.memory import recall, save, validate
from {{cookiecutter.project_slug}}.memory.store import new_entry


def test_new_entry_compliant() -> None:
    entry = new_entry("测试内容", "fact", "project", "test")
    validate(entry)  # 不抛即合规
    assert entry["type"] == "fact"
    assert 0 <= entry["confidence"] <= 1


def test_save_and_recall(tmp_path, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    import {{cookiecutter.project_slug}}.memory.store as mod

    mod.MEMORY_DIR = tmp_path
    mod.HOT_FILE = tmp_path / "hot" / "memories.jsonl"
    mod.COLD_FILE = tmp_path / "cold" / "memories.jsonl"

    entry = new_entry("部署前必须备份", "lesson", "project", "test")
    save(entry)
    hits = recall("备份")
    assert len(hits) == 1
    assert hits[0]["id"] == entry["id"]


def test_recall_scope_filter(tmp_path, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    import {{cookiecutter.project_slug}}.memory.store as mod

    mod.MEMORY_DIR = tmp_path
    mod.HOT_FILE = tmp_path / "hot" / "memories.jsonl"
    mod.COLD_FILE = tmp_path / "cold" / "memories.jsonl"

    save(new_entry("全局偏好", "preference", "global", "test"))
    save(new_entry("项目偏好", "preference", "project", "test"))
    assert len(recall("偏好")) == 2
    assert len(recall("偏好", scope="project")) == 1


def test_invalid_entry_rejected() -> None:
    with pytest.raises(ContractError):
        validate({"id": "x"})  # 缺字段
    with pytest.raises(ContractError):
        validate(
            {
                "id": "x",
                "type": "bad",
                "scope": "project",
                "text": "t",
                "source": "s",
                "confidence": 0.5,
                "created_at": "now",
            }
        )
