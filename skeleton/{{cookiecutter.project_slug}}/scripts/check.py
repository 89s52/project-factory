"""本地全量门禁：ruff、格式、mypy、pytest，再加治理产物 + 流程打卡校验。任一失败返回非 0。"""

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

# 按档位定义流程打卡必须打勾的步骤号。S 档只要求起分支(4)+收尾(7)。
FLOW_REQUIRED_STEPS: dict[str, list[int]] = {
    "S": [4, 7],
    "M": [1, 2, 3, 4, 5, 6, 7],
    "L": [1, 2, 3, 4, 5, 6, 7],
}

TIER_RE = re.compile(r"档位\s*[:：]\s*([SML])")
FLOW_STATUS_RE = re.compile(r"^状态\s*[:：]\s*(\S+)", re.MULTILINE)
FLOW_CHECKBOX_RE = re.compile(r"^-\s*\[([ x])\]\s*(\d+)\.", re.MULTILINE)
# L 档产物字段：「产物：<内容>」，内容像路径（含 / 或 \）时校验存在性。
FLOW_ARTIFACT_RE = re.compile(r"产物\s*[:：]\s*([^\n—]+)")
# 这些产物字段是说明性文字，不是文件路径，不做存在性校验。
_NON_PATH_ARTIFACT_PREFIXES = ("范围", "进展", "门禁", "验收", "feature", "TASKS")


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


def check_task_flow(root: Path) -> list[str]:
    """扫描 flow-*.md，校验流程打卡合规：进行中不跳步、已完成必全勾。返回错误列表。"""
    tier = _detect_tier(root)
    required = FLOW_REQUIRED_STEPS.get(tier, [1, 2, 3, 4, 5, 6, 7])
    errors: list[str] = []
    for flow in sorted(root.glob("flow-*.md")):
        text = flow.read_text(encoding="utf-8")
        status_match = FLOW_STATUS_RE.search(text)
        status = status_match.group(1) if status_match else "未知"
        checked = {int(m.group(2)): (m.group(1) == "x") for m in FLOW_CHECKBOX_RE.finditer(text)}

        if status == "已完成":
            for step in required:
                if not checked.get(step, False):
                    errors.append(
                        f"流程打卡未完成：{flow.name} 状态为已完成，但第 {step} 步未打勾（档位 {tier}）"
                    )
        elif status == "进行中":
            # 已打勾的步骤必须从首个 required 步骤连续向后，不得跳步
            checked_required = [s for s in required if checked.get(s, False)]
            if checked_required:
                max_checked = max(checked_required)
                for step in required:
                    if step < max_checked and not checked.get(step, False):
                        errors.append(
                            f"流程打卡跳步：{flow.name} 第 {max_checked} 步已打勾，但第 {step} 步未打勾"
                        )
        else:
            errors.append(f"流程打卡状态异常：{flow.name} 未识别到「状态：进行中/已完成」")

        # L 档：打卡里写的产物若像文件路径，校验其存在
        if tier == "L":
            for m in FLOW_ARTIFACT_RE.finditer(text):
                artifact = m.group(1).strip()
                if not artifact:
                    continue
                looks_like_path = ("/" in artifact or "\\" in artifact) and not artifact.startswith(
                    _NON_PATH_ARTIFACT_PREFIXES
                )
                if looks_like_path and not (root / artifact).exists():
                    errors.append(f"流程打卡产物不存在：{flow.name} 产物「{artifact}」未找到")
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
    flow_errors = check_task_flow(Path.cwd())
    if flow_errors:
        print("流程打卡门禁失败：")
        for err in flow_errors:
            print(f"  - {err}")
        return 1
    print("流程打卡校验通过")
    print("全部检查通过")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
