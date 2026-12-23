"""本地全量门禁：ruff、格式、mypy、pytest，再加治理产物校验。任一失败返回非 0。"""

from __future__ import annotations

import re
import subprocess
import sys
from pathlib import Path

COMMANDS: list[list[str]] = [
    [sys.executable, "-m", "ruff", "check", "."],
    [sys.executable, "-m", "ruff", "format", "--check", "."],
    [sys.executable, "-m", "mypy", "src"],
    [sys.executable, "-m", "pytest", "-q"],
]

# 按档位定义必须存在的治理产物：(相对路径, 必填章节关键词列表)。
# 关键词匹配 markdown 标题行（# 开头且行内含该词），允许编号格式变化。
# 目录的关键词列表为空，只校验存在性。
GOVERNANCE_REQUIRED: dict[str, list[tuple[str, list[str]]]] = {
    "M": [
        ("TASKS.md", ["待启动", "进行中", "已完成"]),
    ],
    "L": [
        ("TASKS.md", ["待启动", "进行中", "已完成"]),
        ("docs/prd.md", ["概述", "需求清单", "范围边界", "验收标准"]),
        ("docs/cr.md", ["变更内容", "影响分析", "审批"]),
        ("docs/charter.md", ["背景与目标", "范围初框", "立项闸口"]),
        ("project-room/01-initiation", []),
        ("project-room/02-planning", []),
        ("project-room/03-executing", []),
        ("project-room/04-monitoring", []),
        ("project-room/05-closing", []),
        ("project-room/04-monitoring/quality-board.md", ["缺陷", "评审", "测试结果"]),
    ],
}

TIER_RE = re.compile(r"档位\s*[:：]\s*([SML])")


def _detect_tier(root: Path) -> str:
    charter = root / "PROJECT_CONSTITUTION.md"
    if not charter.is_file():
        return "M"  # 读不到宪章时按 M 档保守校验
    text = charter.read_text(encoding="utf-8")
    match = TIER_RE.search(text)
    return match.group(1) if match else "M"


def _has_heading(text: str, keyword: str) -> bool:
    return any(keyword in line for line in text.splitlines() if line.lstrip().startswith("#"))


def check_governance(root: Path) -> list[str]:
    """按档位校验治理产物齐全，返回缺失项列表（空列表=通过）。"""
    tier = _detect_tier(root)
    errors: list[str] = []
    for rel_path, headings in GOVERNANCE_REQUIRED.get(tier, []):
        path = root / rel_path
        if not path.exists():
            errors.append(f"治理产物缺失：{rel_path}（档位 {tier} 必填）")
            continue
        if headings and path.is_file():
            text = path.read_text(encoding="utf-8")
            for keyword in headings:
                if not _has_heading(text, keyword):
                    errors.append(f"治理产物缺章节：{rel_path} 缺少「{keyword}」标题")
    return errors


def main() -> int:
    for command in COMMANDS:
        print(f"$ {' '.join(command)}")
        result = subprocess.run(command, check=False)
        if result.returncode != 0:
            print(f"门禁失败：{' '.join(command)}")
            return result.returncode
    gov_errors = check_governance(Path.cwd())
    if gov_errors:
        print("治理产物门禁失败：")
        for err in gov_errors:
            print(f"  - {err}")
        return 1
    print("治理产物校验通过")
    print("全部检查通过")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
