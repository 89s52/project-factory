"""工具白名单审批闸：非白名单工具不执行，审批结果按 event 契约留痕。"""

from __future__ import annotations

import json
import uuid
from datetime import datetime, timezone
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[3]
WHITELIST_FILE = PROJECT_ROOT / "tool_allow.txt"
APPROVAL_LOG = PROJECT_ROOT / "logs" / "approval.log"


def load_whitelist() -> set[str]:
    """读取 tool_allow.txt，返回允许的工具名集合（忽略空行和 # 注释）。"""
    if not WHITELIST_FILE.is_file():
        return set()
    tools: set[str] = set()
    for line in WHITELIST_FILE.read_text(encoding="utf-8").splitlines():
        stripped = line.strip()
        if stripped and not stripped.startswith("#"):
            tools.add(stripped)
    return tools


def is_allowed(tool: str) -> bool:
    """工具是否在白名单内。"""
    return tool in load_whitelist()


def approve(tool: str, actor: str = "agent") -> bool:
    """审批工具调用：白名单内放行并记 grant，否则拦截并记 deny。

    返回 True 表示允许执行，False 表示拦截。审批结果 append-only 写入 logs/approval.log。
    """
    allowed = is_allowed(tool)
    event = {
        "id": str(uuid.uuid4()),
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "session_id": "unknown",
        "type": "approval_grant" if allowed else "approval_deny",
        "actor": actor,
        "payload": {"tool": tool},
        "success": allowed,
    }
    APPROVAL_LOG.parent.mkdir(parents=True, exist_ok=True)
    with APPROVAL_LOG.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(event, ensure_ascii=False) + "\n")
    return allowed
