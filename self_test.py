"""生成器自测：生成多个场景项目，各跑一遍完整门禁，防止模板腐烂。

用法：
    python self_test.py

每个场景：生成 → 装 dev 依赖 → 跑 scripts/check.py，任一失败立即中止。
"""

from __future__ import annotations

import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any

FACTORY_ROOT = Path(__file__).resolve().parent
GENERATOR = FACTORY_ROOT / "new_project.py"

# 场景：纯骨架普通项目 / 智能体项目（记忆+约束）
# 字段含 str/bool 混合值，显式标注 Any 避免 mypy 推断为 object 后访问报错。
SCENARIOS: list[dict[str, Any]] = [
    {"name": "plain", "packs": "", "extras": "", "desc": "纯骨架普通项目"},
    {
        "name": "agent",
        "packs": "memory,constraint",
        "extras": "",
        "desc": "智能体项目（记忆+约束）",
    },
    {"name": "eval", "packs": "evaluation", "extras": "", "desc": "智能体项目（评估上岗）"},
    {"name": "obs", "packs": "observability", "extras": "", "desc": "智能体项目（可观测审计）"},
    {"name": "ctx", "packs": "context", "extras": "", "desc": "智能体项目（上下文编排）"},
    {"name": "learn", "packs": "learning", "extras": "", "desc": "智能体项目（沉淀进化）"},
    {
        "name": "loop",
        "packs": "learning,evaluation,context",
        "extras": "",
        "desc": "智能体项目（学习闭环）",
    },
    {
        "name": "eng",
        "packs": "fastapi,storage,queue,worker,transport,plugin",
        "extras": "api",
        "desc": "通用工程包全量",
    },
    {
        "name": "gov_l",
        "packs": "",
        "extras": "",
        "tier": "L",
        "desc": "L 档治理产物齐全 + 门禁强制校验",
    },
    {
        "name": "flow_m",
        "packs": "",
        "extras": "",
        "tier": "M",
        "flow_check": True,
        "desc": "M 档流程打卡门禁：连续打勾通过 + 跳步拦截",
    },
    {
        "name": "flow_auto",
        "packs": "",
        "extras": "",
        "tier": "M",
        "flow_auto": True,
        "desc": "流程打卡自动打勾工具（flow.py）：正负向验证 + 门禁通过",
    },
]


def run(cmd: list[str], cwd: Path) -> None:
    print(f"$ {' '.join(cmd)}  (cwd={cwd})")
    result = subprocess.run(cmd, cwd=str(cwd), check=False)
    if result.returncode != 0:
        raise SystemExit(f"自测失败（退出码 {result.returncode}）：{' '.join(cmd)}")


def run_flow_auto(project: Path) -> None:
    """验证 scripts/flow.py：正负向打勾，跑完后状态已完成、全勾，供后续 check.py 校验。"""

    def sh(*args: str) -> subprocess.CompletedProcess[str]:
        return subprocess.run(args, cwd=str(project), capture_output=True, text=True)

    def flow(*args: str) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            [sys.executable, "scripts/flow.py", *args],
            cwd=str(project),
            capture_output=True,
            text=True,
        )

    # step4（分支匹配）/ step7（commit）需要 git：初始化仓库 + 切 feature 分支 + 初始提交
    for cmd in (
        ("git", "init"),
        ("git", "config", "user.email", "self-test@example.com"),
        ("git", "config", "user.name", "self-test"),
        ("git", "checkout", "-b", "feature-TASK-999"),
        ("git", "add", "."),
        ("git", "commit", "-m", "init"),
    ):
        sh(*cmd)
    assert flow("init", "TASK-999").returncode == 0, "flow init 失败"
    # 负向：跳步打勾必须被拒
    r = flow("tick", "4")
    assert r.returncode != 0 and "跳步" in (r.stdout + r.stderr), "跳步未被拦截"
    # 正向：顺序打勾 1-7
    assert flow("tick", "1", "--artifact", "README.md").returncode == 0
    assert flow("tick", "2", "--note", "范围已确认（自测）").returncode == 0
    board = project / "TASKS.md"
    board.write_text(
        board.read_text(encoding="utf-8") + "\n## TASK-999：自测任务\n",
        encoding="utf-8",
    )
    assert flow("tick", "3").returncode == 0
    assert flow("tick", "4").returncode == 0  # 分支匹配
    assert flow("tick", "5").returncode == 0
    assert flow("tick", "6").returncode == 0, "tick 6 门禁未绿"
    assert flow("tick", "7").returncode == 0, "tick 7 收尾失败"
    text = (project / "flow-TASK-999.md").read_text(encoding="utf-8")
    assert "状态：已完成" in text, "收尾后状态未置已完成"
    # 负向：已完成后再打勾必须被拒
    r = flow("tick", "4")
    assert r.returncode != 0 and "已完成" in (r.stdout + r.stderr), "已完成任务未拒绝打勾"
    print("flow_auto 正负向断言通过：跳步/造假被拒，顺序打勾+收尾全通过")


def main() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        tmp_path = Path(tmp)
        for scenario in SCENARIOS:
            print(f"\n=== 场景：{scenario['desc']} ===")
            gen_args = [
                sys.executable,
                str(GENERATOR),
                "--name",
                scenario["name"],
                "--description",
                scenario["desc"],
                "--out",
                str(tmp_path),
                "--packs",
                scenario["packs"],
                "--no-input",
            ]
            if scenario.get("tier"):
                gen_args.extend(["--tier", scenario["tier"]])
            run(gen_args, FACTORY_ROOT)
            project = tmp_path / scenario["name"]
            extras = scenario.get("extras", "")
            all_extras = ["dev", *[item for item in extras.split(",") if item]]
            target = ".[" + ",".join(all_extras) + "]"
            run([sys.executable, "-m", "pip", "install", "-e", target, "--quiet"], project)
            # 核对框架产物：CI 工作流必须存在；能力包声明的 extras 必须已注入 pyproject
            assert (project / ".github" / "workflows" / "ci.yml").is_file(), "缺 CI 工作流"
            pyproject = (project / "pyproject.toml").read_text(encoding="utf-8")
            for extra in [item for item in extras.split(",") if item]:
                assert f"{extra} = " in pyproject, f"pyproject 未注入 {extra} 依赖组"
            if scenario.get("flow_check"):
                flow = project / "flow-T999.md"
                flow.write_text(
                    "# 流程打卡 · TASK-999\n状态：进行中\n分支：feature-T999\n## 打卡\n"
                    "- [x] 1. 需求分析 — 产物： — \n"
                    "- [x] 2. 范围确认 — 产物：范围已确认（对话 2026-12-23）— \n"
                    "- [x] 3. 任务分解 — 产物：TASKS.md — \n"
                    "- [x] 4. 起分支 — 产物：feature-T999 — \n"
                    "- [ ] 5. 进度 — 产物： — \n",
                    encoding="utf-8",
                )
            if scenario.get("flow_auto"):
                run_flow_auto(project)
            run([sys.executable, "scripts/check.py"], project)
            # L 档：enforcement 负向断言 —— 删掉一个必填治理产物，门禁必须返回非 0
            if scenario.get("tier") == "L":
                victim = project / "docs" / "cr.md"
                victim.unlink()
                fail = subprocess.run(
                    [sys.executable, "scripts/check.py"],
                    cwd=str(project),
                    capture_output=True,
                    text=True,
                )
                assert fail.returncode != 0, "L 档治理门禁未生效：缺文件却通过"
                assert "治理产物" in (fail.stdout + fail.stderr), "门禁未报治理产物缺失"
                print("enforcement 负向断言通过：缺文件被门禁拦截")
            # flow_check：把打卡改成跳步，门禁必须返回非 0
            if scenario.get("flow_check"):
                flow.write_text(
                    "# 流程打卡 · TASK-999\n状态：进行中\n## 打卡\n"
                    "- [x] 1. 需求分析 — 产物： — \n"
                    "- [ ] 2. 范围确认 — 产物： — \n"
                    "- [x] 3. 任务分解 — 产物： — \n",
                    encoding="utf-8",
                )
                fail = subprocess.run(
                    [sys.executable, "scripts/check.py"],
                    cwd=str(project),
                    capture_output=True,
                    text=True,
                )
                assert fail.returncode != 0, "流程打卡门禁未生效：跳步却通过"
                assert "流程打卡" in (fail.stdout + fail.stderr), "门禁未报流程打卡跳步"
                print("流程打卡负向断言通过：跳步被门禁拦截")
            print(f"通过：{scenario['desc']}")
    print("\n全部场景通过 ✅")


if __name__ == "__main__":
    main()
