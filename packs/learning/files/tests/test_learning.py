"""learning 能力包测试。"""

from __future__ import annotations

import json

from {{cookiecutter.project_slug}}.learning import (
    LEARN_TRIGGERS,
    candidate_from_event,
    learn,
    load_skills,
    save_skill,
    slugify,
    subscribe,
    validate_skill,
)


def _valid_skill(**overrides) -> dict:  # type: ignore[no-untyped-def]
    skill = {
        "name": "deploy-skill",
        "description": "部署前先跑门禁",
        "when": "需要部署时",
        "steps": ["跑门禁", "通过后部署"],
        "verify": "部署后服务可用",
        "version": 1,
        "status": "candidate",
        "source": "agent",
        "created_at": "2026-01-01T00:00:00+00:00",
    }
    skill.update(overrides)
    return skill


def test_validate_skill_valid() -> None:
    assert validate_skill(_valid_skill()) is True


def test_validate_skill_missing_field() -> None:
    bad = _valid_skill()
    del bad["when"]
    assert validate_skill(bad) is False


def test_validate_skill_bad_name() -> None:
    assert validate_skill(_valid_skill(name="Bad Name")) is False
    assert validate_skill(_valid_skill(name="")) is False


def test_validate_skill_bad_status_source() -> None:
    assert validate_skill(_valid_skill(status="draft")) is False
    assert validate_skill(_valid_skill(source="robot")) is False


def test_validate_skill_bad_steps_and_version() -> None:
    assert validate_skill(_valid_skill(steps=[])) is False
    assert validate_skill(_valid_skill(steps=["ok", ""])) is False
    assert validate_skill(_valid_skill(version=0)) is False
    assert validate_skill(_valid_skill(version=True)) is False


def test_slugify() -> None:
    assert slugify("Deploy Skill!") == "deploy-skill"
    assert slugify("  A---B  ") == "a-b"
    assert slugify("中文") == "skill"


def test_save_and_load_roundtrip(tmp_path) -> None:  # type: ignore[no-untyped-def]
    skills = tmp_path / "skills"
    assert save_skill(_valid_skill(), skills) is not None
    loaded = load_skills(skills)
    assert len(loaded) == 1
    assert loaded[0]["name"] == "deploy-skill"
    assert (skills / "deploy-skill.json").exists()


def test_save_skill_rejects_invalid(tmp_path) -> None:  # type: ignore[no-untyped-def]
    skills = tmp_path / "skills"
    assert save_skill({"name": "x"}, skills) is None
    assert not skills.exists()


def test_load_skills_skips_bad_file(tmp_path) -> None:  # type: ignore[no-untyped-def]
    skills = tmp_path / "skills"
    skills.mkdir()
    (skills / "bad.json").write_text("not json", encoding="utf-8")
    (skills / "ok.json").write_text(json.dumps(_valid_skill(name="ok-skill")), encoding="utf-8")
    loaded = load_skills(skills)
    assert [s["name"] for s in loaded] == ["ok-skill"]


def test_candidate_from_review_event() -> None:
    event = {
        "type": "review",
        "timestamp": "2026-01-02T00:00:00+00:00",
        "payload": {
            "skill_name": "fix-flaky-test",
            "lesson": "测试前先清理临时文件",
            "when": "跑测试时",
            "steps": ["清理临时文件", "再跑测试"],
            "verify": "测试稳定通过",
        },
    }
    skill = candidate_from_event(event)
    assert skill is not None
    assert skill["name"] == "fix-flaky-test"
    assert skill["status"] == "candidate"
    assert skill["source"] == "agent"
    assert skill["version"] == 1
    assert skill["steps"] == ["清理临时文件", "再跑测试"]


def test_subscribe_emits_candidate_patch(tmp_path) -> None:  # type: ignore[no-untyped-def]
    import {{cookiecutter.project_slug}}.learning.store as mod
    from {{cookiecutter.project_slug}}.events import EventBus

    mod.SKILLS_DIR = tmp_path
    bus = EventBus()
    subscribe(bus, skills_dir=tmp_path)
    bus.publish(
        {
            "type": "review",
            "actor": "agent",
            "payload": {"skill_name": "rev-x", "lesson": "复盘经验"},
        }
    )
    assert (tmp_path / "rev-x.json").exists()
    patches = bus.of_type("skill_patch")
    assert len(patches) == 1
    assert patches[0]["payload"]["status"] == "candidate"
    assert patches[0]["payload"]["skill_name"] == "rev-x"


def test_candidate_from_task_fail_with_defaults() -> None:
    event = {"type": "task_fail", "payload": {}}
    skill = candidate_from_event(event)
    assert skill is not None
    assert skill["name"] == "lesson"
    assert skill["status"] == "candidate"
    assert skill["steps"]  # 非空


def test_candidate_ignores_other_events() -> None:
    assert candidate_from_event({"type": "tool_call", "payload": {}}) is None
    assert "review" in LEARN_TRIGGERS
    assert "task_fail" in LEARN_TRIGGERS


def test_learn_dedup_and_persist(tmp_path) -> None:  # type: ignore[no-untyped-def]
    skills = tmp_path / "skills"
    events = [
        {"type": "review", "payload": {"skill_name": "a", "lesson": "A"}},
        {"type": "review", "payload": {"skill_name": "a", "lesson": "A"}},  # 重复
        {"type": "task_fail", "payload": {"skill_name": "b", "lesson": "B"}},
        {"type": "tool_call", "payload": {}},  # 非触发，忽略
    ]
    added = learn(events, skills)
    assert {s["name"] for s in added} == {"a", "b"}
    assert len(load_skills(skills)) == 2
