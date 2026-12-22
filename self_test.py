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

FACTORY_ROOT = Path(__file__).resolve().parent
GENERATOR = FACTORY_ROOT / "new_project.py"

# 场景：纯骨架普通项目 / 智能体项目（记忆+约束）
SCENARIOS = [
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
]


def run(cmd: list[str], cwd: Path) -> None:
    print(f"$ {' '.join(cmd)}  (cwd={cwd})")
    result = subprocess.run(cmd, cwd=str(cwd), check=False)
    if result.returncode != 0:
        raise SystemExit(f"自测失败（退出码 {result.returncode}）：{' '.join(cmd)}")


def main() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        tmp_path = Path(tmp)
        for scenario in SCENARIOS:
            print(f"\n=== 场景：{scenario['desc']} ===")
            run(
                [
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
                ],
                FACTORY_ROOT,
            )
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
            run([sys.executable, "scripts/check.py"], project)
            print(f"通过：{scenario['desc']}")
    print("\n全部场景通过 ✅")


if __name__ == "__main__":
    main()
