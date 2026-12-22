"""热冷分层记忆存储：写入校验契约，关键词检索跨热冷两层。"""

from __future__ import annotations

import json
import uuid
from datetime import datetime, timezone
from pathlib import Path

from {{cookiecutter.project_slug}}.errors import ContractError

PROJECT_ROOT = Path(__file__).resolve().parents[3]
MEMORY_DIR = PROJECT_ROOT / "memories"
HOT_FILE = MEMORY_DIR / "hot" / "memories.jsonl"
COLD_FILE = MEMORY_DIR / "cold" / "memories.jsonl"

REQUIRED_FIELDS = {"id", "type", "scope", "text", "source", "confidence", "created_at"}
VALID_TYPES = {"fact", "preference", "decision", "lesson", "context"}
VALID_SCOPES = {"global", "project", "task", "session"}
HOT_CHAR_LIMIT = 2000


def validate(entry: dict) -> None:
    """校验记忆条目符合 memory 契约，不合规抛 ContractError。"""
    missing = REQUIRED_FIELDS - set(entry)
    if missing:
        raise ContractError(f"记忆缺字段: {missing}")
    if entry["type"] not in VALID_TYPES:
        raise ContractError(f"非法 type: {entry['type']}")
    if entry["scope"] not in VALID_SCOPES:
        raise ContractError(f"非法 scope: {entry['scope']}")
    if not isinstance(entry["confidence"], int | float) or not 0 <= entry["confidence"] <= 1:
        raise ContractError("confidence 必须在 0~1")
    if not entry["text"].strip():
        raise ContractError("text 不能为空")


def save(entry: dict) -> str:
    """校验后写入热记忆；返回条目 id。超长文本会被拒绝（应拆分）。"""
    validate(entry)
    if len(entry["text"]) > HOT_CHAR_LIMIT:
        raise ContractError(
            f"热记忆单条超限 {len(entry['text'])} > {HOT_CHAR_LIMIT}，请拆分或下沉 cold"
        )
    entry.setdefault("accessed_count", 0)
    entry.setdefault("last_accessed_at", None)
    entry.setdefault("tags", [])
    HOT_FILE.parent.mkdir(parents=True, exist_ok=True)
    with HOT_FILE.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(entry, ensure_ascii=False) + "\n")
    return entry["id"]


def _read_jsonl(path: Path) -> list[dict]:
    if not path.is_file():
        return []
    rows: list[dict] = []
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line:
            rows.append(json.loads(line))
    return rows


def recall(keyword: str, scope: str | None = None) -> list[dict]:
    """关键词检索热+冷两层；可选按 scope 过滤。命中按 accessed_count 降序。"""
    results: list[dict] = []
    for entry in _read_jsonl(HOT_FILE) + _read_jsonl(COLD_FILE):
        text = entry.get("text", "")
        if keyword.lower() in text.lower():
            if scope is None or entry.get("scope") == scope:
                results.append(entry)
    results.sort(key=lambda e: e.get("accessed_count", 0), reverse=True)
    return results


def new_entry(
    text: str,
    type_: str,
    scope: str,
    source: str,
    confidence: float = 0.8,
) -> dict:
    """构造一条合规的新记忆条目（不含落盘）。"""
    entry = {
        "id": str(uuid.uuid4()),
        "type": type_,
        "scope": scope,
        "text": text,
        "source": source,
        "confidence": confidence,
        "created_at": datetime.now(timezone.utc).isoformat(),
    }
    validate(entry)
    return entry
