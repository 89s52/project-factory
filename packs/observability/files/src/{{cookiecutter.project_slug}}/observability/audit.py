"""审计哈希链：h(n) = sha256(h(n-1) + record)，只追加、可 verify 不可抵赖。

链上每条记录带 prev_hash 与 hash 两字段；首条 prev_hash 为全零创世值。
verify() 逐条重算哈希，任何断裂/篡改返回 False——审计可追溯、不可抵赖。
纯标准库实现（hashlib/json/pathlib），抄自 pm-kernel 已验证实现。
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

GENESIS = "0" * 64


def chain_hash(prev: str, record: dict[str, Any]) -> str:
    """h = sha256(prev + record 的紧凑 JSON)。"""
    body = json.dumps(record, ensure_ascii=False, separators=(",", ":"))
    return hashlib.sha256((prev + body).encode("utf-8")).hexdigest()


def read_chain(path: Path) -> list[dict[str, Any]]:
    """读全部审计记录；文件不存在返回空链。"""
    if not path.is_file():
        return []
    return [
        json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()
    ]


def append(path: Path, record: dict[str, Any]) -> dict[str, Any]:
    """追加一条审计记录并盖上链哈希；返回带 prev_hash/hash 的完整记录。"""
    chain = read_chain(path)
    prev = str(chain[-1]["hash"]) if chain else GENESIS
    body = {**record, "prev_hash": prev}
    entry = {**body, "hash": chain_hash(prev, body)}
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as f:
        f.write(json.dumps(entry, ensure_ascii=False, separators=(",", ":")) + "\n")
    return entry


def verify(path: Path) -> bool:
    """校验整条链：逐条重算哈希，任何断裂/篡改返回 False。"""
    prev = GENESIS
    for entry in read_chain(path):
        stated = entry.get("hash")
        body = {k: v for k, v in entry.items() if k != "hash"}
        if not isinstance(stated, str) or chain_hash(prev, body) != stated:
            return False
        prev = stated
    return True
