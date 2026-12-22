"""沉淀与进化支柱：从复盘/失败事件产出 candidate 技能，写入 skills/。

只产出 candidate（status=candidate, source=agent）；转 active/rejected 由
evaluation 负责。两包不互相 import，只靠 skills/ 文件契约通信。
"""

from __future__ import annotations

import json
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

PROJECT_ROOT = Path(__file__).resolve().parents[3]
SKILLS_DIR = PROJECT_ROOT / "skills"

SKILL_REQUIRED = {
    "name",
    "description",
    "when",
    "steps",
    "verify",
    "version",
    "status",
    "source",
    "created_at",
}
VALID_STATUS = {"candidate", "active", "rejected"}
VALID_SOURCE = {"human", "agent"}
NAME_PATTERN = re.compile(r"^[a-z0-9-]+$")
LEARN_TRIGGERS = {"review", "task_fail"}


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def slugify(text: str) -> str:
    """把任意文本转成 kebab-case 技能名。"""
    slug = re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")
    return re.sub(r"-{2,}", "-", slug) or "skill"


def validate_skill(skill: dict) -> bool:
    """手检 skill 契约（contracts/skill.schema.json），不合规返回 False。"""
    if not isinstance(skill, dict):
        return False
    if SKILL_REQUIRED - set(skill):
        return False
    if not NAME_PATTERN.match(str(skill.get("name", ""))):
        return False
    for key in ("description", "when", "verify"):
        value = skill.get(key)
        if not isinstance(value, str) or not value.strip():
            return False
    steps = skill.get("steps")
    if not isinstance(steps, list) or not steps:
        return False
    if any(not isinstance(s, str) or not s.strip() for s in steps):
        return False
    version = skill.get("version")
    if isinstance(version, bool) or not isinstance(version, int) or version < 1:
        return False
    if skill.get("status") not in VALID_STATUS:
        return False
    if skill.get("source") not in VALID_SOURCE:
        return False
    return True


def skill_file(name: str, skills_dir: Path | None = None) -> Path:
    return (skills_dir or SKILLS_DIR) / f"{name}.json"


def load_skills(skills_dir: Path | None = None) -> list[dict]:
    """读取 skills/ 下所有合规技能，坏文件跳过。"""
    base = skills_dir or SKILLS_DIR
    if not base.exists():
        return []
    result: list[dict] = []
    for path in sorted(base.glob("*.json")):
        try:
            skill = json.loads(path.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError):
            continue
        if validate_skill(skill):
            result.append(skill)
    return result


def save_skill(skill: dict, skills_dir: Path | None = None) -> Path | None:
    """校验通过后写盘，返回路径；不合规返回 None。"""
    if not validate_skill(skill):
        return None
    base = skills_dir or SKILLS_DIR
    base.mkdir(parents=True, exist_ok=True)
    path = skill_file(skill["name"], base)
    path.write_text(json.dumps(skill, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return path


def candidate_from_event(event: dict) -> dict | None:
    """从 review/task_fail 事件构造一个 candidate 技能；其他类型返回 None。"""
    if event.get("type") not in LEARN_TRIGGERS:
        return None
    payload = event.get("payload") or {}
    lesson = str(payload.get("lesson") or "").strip()
    name = slugify(str(payload.get("skill_name") or lesson or "lesson"))
    return {
        "name": name,
        "description": lesson or "从运行中沉淀的经验",
        "when": str(payload.get("when") or "遇到类似情形时"),
        "steps": payload.get("steps") or [lesson or "复盘并修正做法"],
        "verify": str(payload.get("verify") or "再次出现时行为已纠正"),
        "version": 1,
        "status": "candidate",
        "source": "agent",
        "created_at": str(event.get("timestamp") or _now()),
    }


def learn(events: list[dict], skills_dir: Path | None = None) -> list[dict]:
    """扫描事件流，对复盘/失败事件产出 candidate 并存盘，去重，返回新增列表。"""
    existing = {s["name"] for s in load_skills(skills_dir)}
    added: list[dict] = []
    for event in events:
        skill = candidate_from_event(event)
        if skill is None or skill["name"] in existing:
            continue
        if save_skill(skill, skills_dir) is None:
            continue
        existing.add(skill["name"])
        added.append(skill)
    return added


def subscribe(bus: Any, actor: str = "agent", skills_dir: Path | None = None) -> None:
    """订阅复盘/失败事件，产出 candidate 技能并发布 skill_patch 事件。

    bus 只需具备 subscribe(type, cb) / publish(event)（duck-typed）；
    本包不 import 骨架或其他能力包，符合包间解耦红线。
    """

    def _on_event(event: dict[str, Any]) -> None:
        added = learn([event], skills_dir)
        for skill in added:
            bus.publish(
                {
                    "type": "skill_patch",
                    "actor": actor,
                    "success": True,
                    "payload": {
                        "skill_name": skill["name"],
                        "status": "candidate",
                        "skill": skill,
                    },
                }
            )

    for event_type in LEARN_TRIGGERS:
        bus.subscribe(event_type, _on_event)
