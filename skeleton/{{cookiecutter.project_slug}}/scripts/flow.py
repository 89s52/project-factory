"""流程打卡自动化工具：根据真实事件验证后在 flow-<TASK-ID>.md 上打勾，防造假。



用法：

    python scripts/flow.py init <TASK-ID> [--branch feature-TASK-ID]   # 新建打卡文件

    python scripts/flow.py tick <步骤> [--task TASK-ID] [--artifact 路径] [--note 留痕]

    python scripts/flow.py status [--task TASK-ID]                      # 只读查看进度



<步骤> 接受数字 1-7 或别名（需求/范围/任务/分支/进度/质量/收尾）。



防造假：tick 会先校验该步的客观事件是否真实发生，未发生则拒绝打勾并返回非 0。

核心逻辑（FlowFile / verify_*）与 CLI 分离，预留 MCP 直接 import 调用。

只用标准库。格式契约与 scripts/check.py 的 check_task_flow 正则保持一致。

"""

from __future__ import annotations

import argparse
import re
import subprocess
import sys
from datetime import date
from pathlib import Path

# ---- 格式契约（与 laws/templates/flow.md、scripts/check.py 保持一致）----

FLOW_STATUS_RE = re.compile(r"^状态\s*[:：]\s*(\S+)", re.MULTILINE)

FLOW_BRANCH_RE = re.compile(r"^分支\s*[:：]\s*(\S+)", re.MULTILINE)

# 捕获：前缀、勾选符 x/空格、中间、步骤号、行尾剩余

FLOW_LINE_RE = re.compile(r"^(\s*-\s*\[)([ x])(\]\s*)(\d+)\.(.*)$", re.MULTILINE)

TIER_RE = re.compile(r"档位\s*[:：]\s*([SML])")

TASK_ID_RE = re.compile(r"TASK-\d+", re.IGNORECASE)

FEATURE_RE = re.compile(r"feature[-_/](TASK-\d+)", re.IGNORECASE)


# 七步元数据：步骤号 -> (名称, 默认产物说明)

STEPS: dict[int, tuple[str, str]] = {
    1: ("需求分析", "需求产物"),
    2: ("范围确认", "范围确认记录"),
    3: ("任务分解", "看板任务条目"),
    4: ("起分支", "feature 分支"),
    5: ("进度", "进展回写"),
    6: ("质量", "门禁绿"),
    7: ("收尾", "验收 + 复盘 + commit"),
}

ALIASES: dict[str, int] = {
    "需求": 1,
    "需求分析": 1,
    "范围": 2,
    "范围确认": 2,
    "任务": 3,
    "任务分解": 3,
    "看板": 3,
    "分支": 4,
    "起分支": 4,
    "进度": 5,
    "质量": 6,
    "门禁": 6,
    "收尾": 7,
}

REQUIRED_BY_TIER: dict[str, list[int]] = {
    "S": [4, 7],
    "M": [1, 2, 3, 4, 5, 6, 7],
    "L": [1, 2, 3, 4, 5, 6, 7],
}


INIT_TEMPLATE = """# 流程打卡 · {task_id}

> 任务级流程打卡记录。每步完成后打勾 + 填日期 + 写产物。门禁 scripts/check.py 硬卡跳步。
> 用 `python scripts/flow.py tick <步>` 自动验证后打勾；手动改坏格式会被门禁拒绝。
> 规范见 laws/01-agent.md §开发闭环七步打卡。S 档只要求第 4、7 步。

状态：进行中
分支：{branch}

## 打卡
- [ ] 1. 需求分析 — 产物： —
- [ ] 2. 范围确认 — 产物：范围已确认（对话 YYYY-MM-DD）—
- [ ] 3. 任务分解 — 产物：TASKS.md —
- [ ] 4. 起分支   — 产物：{branch} —
- [ ] 5. 进度     — 产物：进展回写 —
- [ ] 6. 质量     — 产物：门禁绿 —
- [ ] 7. 收尾     — 产物：验收 + 复盘 + commit —
"""


class FlowError(Exception):
    """打卡操作失败（校验未通过 / 跳步 / 文件缺失等）。"""


def _git(root: Path, *args: str) -> subprocess.CompletedProcess[str]:
    """在 root 下执行 git 命令，返回完成结果（不抛异常）。"""

    return subprocess.run(
        ["git", "-C", str(root), *args],
        capture_output=True,
        text=True,
    )


def detect_task_id(root: Path) -> str | None:
    """从当前 git 分支名解析 TASK-ID（feature-TASK-005-xxx -> TASK-005）。"""

    result = _git(root, "rev-parse", "--abbrev-ref", "HEAD")

    if result.returncode != 0:
        return None

    branch = result.stdout.strip()

    match = FEATURE_RE.search(branch)

    return match.group(1).upper() if match else None


def detect_tier(root: Path) -> str:
    """读 PROJECT_CONSTITUTION.md 的档位，读不到按 M 档保守处理（与 check.py 一致）。"""

    charter = root / "PROJECT_CONSTITUTION.md"

    if not charter.is_file():
        return "M"

    match = TIER_RE.search(charter.read_text(encoding="utf-8"))

    return match.group(1) if match else "M"


class FlowFile:
    """对单个 flow-<TASK-ID>.md 的读写与校验。核心逻辑，可被 MCP 复用。"""

    def __init__(self, root: Path, task_id: str | None = None) -> None:
        self.root = root

        if task_id:
            self.task_id = task_id.upper()

        else:
            detected = detect_task_id(root)

            if not detected:
                raise FlowError("无法从当前分支解析 TASK-ID，请用 --task 指定")

            self.task_id = detected

        self.path = root / f"flow-{self.task_id}.md"

    # ---- 基础读写 ----

    def exists(self) -> bool:
        return self.path.is_file()

    def read(self) -> str:
        if not self.path.is_file():
            raise FlowError(f"打卡文件不存在：{self.path.name}（先 flow init {self.task_id}）")

        return self.path.read_text(encoding="utf-8")

    def _write_atomic(self, text: str) -> None:
        """原子写：先写 .tmp，成功后 rename 覆盖，避免半写状态。"""

        tmp = self.path.with_suffix(self.path.suffix + ".tmp")

        tmp.write_text(text, encoding="utf-8")

        tmp.replace(self.path)

    # ---- 解析 ----

    def status(self) -> str:
        match = FLOW_STATUS_RE.search(self.read())

        return match.group(1) if match else "未知"

    def checked_steps(self) -> set[int]:
        return {int(m.group(4)) for m in FLOW_LINE_RE.finditer(self.read()) if m.group(2) == "x"}

    def render_status(self) -> str:
        text = self.read()

        lines = [f"# flow-{self.task_id}（状态：{self.status()}）"]

        for m in FLOW_LINE_RE.finditer(text):
            mark = "[x]" if m.group(2) == "x" else "[ ]"

            step = int(m.group(4))

            name = STEPS.get(step, ("?", ""))[0]

            lines.append(f"  {mark} {step}. {name}")

        return "\n".join(lines)

    # ---- 校验 ----

    def _required(self) -> list[int]:
        return REQUIRED_BY_TIER.get(detect_tier(self.root), [1, 2, 3, 4, 5, 6, 7])

    def _assert_no_skip(self, step: int) -> None:
        """进行中状态：要打 step，必须所有更小的 required 步骤已打勾。"""

        required = self._required()

        if step not in required:
            return  # 非必填步骤不卡连续

        checked = self.checked_steps()

        missing = [s for s in required if s < step and s not in checked]

        if missing:
            raise FlowError(
                f"跳步被拒：第 {step} 步之前需先打勾 {missing}（门禁硬卡，进行中不得跳步）"
            )

    def verify(self, step: int, artifact: str | None, note: str | None) -> tuple[bool, str]:
        """校验第 step 步的客观事件是否真实发生。返回 (通过, 原因)。"""

        if step == 1:
            if not artifact:
                return False, "需求分析需要 --artifact 指向产物文件（校验其存在）"

            if not (self.root / artifact).exists():
                return False, f"需求产物不存在：{artifact}"

            return True, "ok"

        if step == 2:
            if not note:
                return False, "范围确认需要 --note 留痕（声明式，记录不可篡改但无法验证对话）"

            return True, "ok（声明式留痕）"

        if step == 3:
            board = self.root / "TASKS.md"

            if not board.is_file():
                return False, "找不到 TASKS.md"

            if self.task_id.upper() not in board.read_text(encoding="utf-8").upper():
                return False, f"TASKS.md 中未找到 {self.task_id} 条目"

            return True, "ok"

        if step == 4:
            result = _git(self.root, "rev-parse", "--abbrev-ref", "HEAD")

            branch = result.stdout.strip() if result.returncode == 0 else ""

            if self.task_id.upper() not in branch.upper():
                return (
                    False,
                    f"当前分支「{branch}」与 {self.task_id} 不匹配，请先切到 feature-{self.task_id}",
                )

            return True, "ok"

        if step == 5:
            return True, "声明式（持续回写进展）"

        if step == 6:
            check = self.root / "scripts" / "check.py"

            if not check.is_file():
                return False, "找不到 scripts/check.py，无法验证门禁"

            result = subprocess.run(
                [sys.executable, str(check)],
                cwd=self.root,
                capture_output=True,
                text=True,
            )

            if result.returncode != 0:
                tail = (
                    result.stdout.strip().splitlines()[-3:]
                    + result.stderr.strip().splitlines()[-3:]
                )

                return False, "门禁未绿：\n" + "\n".join(tail)

            return True, "ok"

        if step == 7:
            result = _git(self.root, "rev-list", "--count", "HEAD")

            if result.returncode != 0 or int(result.stdout.strip() or "0") == 0:
                return False, "没有 git commit，无法收尾"

            checked = self.checked_steps()
            # 排除即将打勾的第 7 步本身，只校验其余必填步骤已完成
            missing = [s for s in self._required() if s != step and s not in checked]
            if missing:
                return False, f"收尾前需先打勾全部必填步骤，缺：{missing}"
            return True, "ok"

        return False, f"未知步骤：{step}"

    # ---- 操作 ----

    def init(self, branch: str | None = None) -> Path:
        if self.path.exists():
            raise FlowError(f"打卡文件已存在：{self.path.name}（不覆盖）")

        branch = branch or f"feature-{self.task_id}"

        self._write_atomic(INIT_TEMPLATE.format(task_id=self.task_id, branch=branch))

        return self.path

    def tick(
        self,
        step: int,
        artifact: str | None = None,
        note: str | None = None,
        when: str | None = None,
    ) -> None:
        if step not in STEPS:
            raise FlowError(f"步骤必须在 1-7 之间，收到：{step}")

        if self.status() == "已完成":
            raise FlowError("该任务已完成，不再打勾")

        self._assert_no_skip(step)

        ok, reason = self.verify(step, artifact, note)

        if not ok:
            raise FlowError(f"第 {step} 步校验未通过，拒绝打勾：{reason}")

        name, _ = STEPS[step]

        art = artifact or note or STEPS[step][1]

        when = when or date.today().isoformat()

        new_line = f"- [x] {step}. {name:<4} — 产物：{art} — {when}"

        text = self.read()

        def repl(match: re.Match[str]) -> str:
            if int(match.group(4)) == step:
                return new_line

            return match.group(0)

        new_text = FLOW_LINE_RE.sub(repl, text)

        # 第 7 步通过后，若必填步骤全勾，自动置状态为已完成

        if step == 7:
            required = self._required()

            now_checked = self.checked_steps() | {7}

            if all(s in now_checked for s in required):
                new_text = FLOW_STATUS_RE.sub("状态：已完成", new_text, count=1)

        self._write_atomic(new_text)


# ---- CLI ----


def _parse_step(value: str) -> int:
    if value.isdigit():
        return int(value)

    if value in ALIASES:
        return ALIASES[value]

    raise FlowError(f"无法识别步骤「{value}」（用数字 1-7 或别名）")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="flow",
        description="流程打卡自动化：验证真实事件后在 flow-<TASK-ID>.md 打勾，防造假。",
    )

    sub = parser.add_subparsers(dest="cmd", required=True)

    p_init = sub.add_parser("init", help="新建打卡文件")

    p_init.add_argument("task_id")

    p_init.add_argument("--branch", default=None)

    p_tick = sub.add_parser("tick", help="校验后打勾某一步")

    p_tick.add_argument("step")

    p_tick.add_argument("--task", default=None)

    p_tick.add_argument("--artifact", default=None, help="产物相对路径（步骤 1 校验存在）")

    p_tick.add_argument("--note", default=None, help="留痕文字（步骤 2 声明式）")

    p_status = sub.add_parser("status", help="查看打卡进度（只读）")

    p_status.add_argument("--task", default=None)

    args = parser.parse_args(argv)

    root = Path.cwd()

    try:
        if args.cmd == "init":
            flow = FlowFile(root, args.task_id)

            path = flow.init(args.branch)

            print(f"已创建：{path.name}")

            return 0

        if args.cmd == "status":
            flow = FlowFile(root, args.task)

            print(flow.render_status())

            return 0

        if args.cmd == "tick":
            step = _parse_step(args.step)

            flow = FlowFile(root, args.task)

            flow.tick(step, args.artifact, args.note)

            print(f"已打勾：第 {step} 步（{STEPS[step][0]}）")

            return 0

    except FlowError as exc:
        print(f"flow 错误：{exc}", file=sys.stderr)

        return 1

    return 1


if __name__ == "__main__":
    raise SystemExit(main())
