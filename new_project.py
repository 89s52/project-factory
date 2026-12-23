"""project-factory 离线生成器：一条命令生成自带纪律的新项目。

用法：
    python new_project.py --name "邮件智能体" --out D:/work --packs memory,constraint
    python new_project.py --name "订单服务" --out D:/work --packs fastapi,storage --git

能力包见 packs/ 目录；通用工程类与智能体六支柱可混用。
"""

from __future__ import annotations

import argparse
import json
import re
import shutil
import subprocess
import tomllib
from datetime import datetime, timezone
from pathlib import Path

FACTORY_ROOT = Path(__file__).resolve().parent
SKELETON_DIR = FACTORY_ROOT / "skeleton" / "{{cookiecutter.project_slug}}"
PACKS_ROOT = FACTORY_ROOT / "packs"
CONTRACTS_DIR = FACTORY_ROOT / "contracts"
LAWS_DIR = FACTORY_ROOT / "laws"
AGENT_LAW_FILE = LAWS_DIR / "01-agent.md"
DEFAULTS_FILE = FACTORY_ROOT / "cookiecutter.json"

# 入口文件（AGENTS.md / CLAUDE.md / .trae）放核心纪律精简版 + 引导读 laws/ 全文，
# 不塞全文避免双份维护。即使智能体不读 laws/，入口也能给底线约束。
CORE_RULES = """# 开工必读（核心纪律）

> 完整规范见项目根 `laws/` 目录：`01-agent.md`（智能体行为）、`02-framework.md`（框架工程）、`03-governance.md`（项目管理）。开工前先读 `AI_INDEX.md`。

1. 进场顺序：先读 AI_INDEX.md → 读 laws/ 三块规范 → 看任务看板认领 → 跑门禁确认基线绿，才改代码。
2. 只做用户要求的事，不顺手重构、不扩大范围。范围不清立即停手问，不猜不补不砍。
3. 发现需改冻结契约或扩范围，写变更说明等确认，禁止"先做了再说"。
4. 产物必须落盘给可定位路径，不在对话里交付最终产物。
5. 失败说清哪步/什么错/影响什么，不静默吞错、不粉饰未完成。
6. 冻结契约（宪章/LAYOUT/contracts/laws 正文）不得私改，改前写变更记录经确认。
7. 提交前跑门禁全绿；本地 commit 可随时，push 需用户明确要求。
"""

PLACEHOLDER = re.compile(r"\{\{\s*cookiecutter\.([a-zA-Z_][a-zA-Z0-9_]*)\s*\}\}")

# 选了这些能力包即视为智能体项目，宪章注入六支柱声明
AGENT_PACKS = {
    "memory",
    "constraint",
    "learning",
    "evaluation",
    "observability",
    "context",
}


def load_defaults() -> dict[str, object]:
    raw = json.loads(DEFAULTS_FILE.read_text(encoding="utf-8"))
    return {key: (value[0] if isinstance(value, list) else value) for key, value in raw.items()}


def slugify(name: str) -> str:
    return re.sub(r"[^a-z0-9_]+", "_", name.lower().replace("-", "_")).strip("_")


def build_context(args: argparse.Namespace) -> dict[str, str]:
    context = {key: str(value) for key, value in load_defaults().items()}
    if args.name:
        slug = slugify(args.name)
        if not slug:
            raise SystemExit('项目名需含英文或数字（用于生成包名），如 "Quote Tool"')
        context["project_name"] = args.name
        context["project_slug"] = slug
        context["project_slug_upper"] = slug.upper()
    if args.description:
        context["project_short_description"] = args.description
    context["init_git"] = "y" if args.git else "n"
    context["ruff_target"] = "py" + context["python_version"].replace(".", "")
    context["generated_at"] = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    context["tier"] = getattr(args, "tier", "M")
    context["grade"] = getattr(args, "grade", "C")
    return context


def render(text: str, context: dict[str, str]) -> str:
    def replace(match: re.Match[str]) -> str:
        key = match.group(1)
        if key not in context:
            raise KeyError(f"未定义的占位符: cookiecutter.{key}")
        return context[key]

    return PLACEHOLDER.sub(replace, text)


def render_tree(destination: Path, context: dict[str, str]) -> None:
    """复制骨架目录，按占位符重命名目录/文件、重写文本内容。"""
    shutil.copytree(SKELETON_DIR, destination)

    # 先重命名（从深到浅，避免父目录改名后子路径失效）
    for path in sorted(destination.rglob("*"), key=lambda item: len(item.parts), reverse=True):
        new_name = render(path.name, context)
        if new_name != path.name:
            path.rename(path.with_name(new_name))

    # 再替换文本内容
    text_suffixes = {".py", ".toml", ".md", ".yaml", ".yml", ".ini", ".txt", ".json"}
    for path in destination.rglob("*"):
        if path.is_file() and path.suffix in text_suffixes:
            try:
                path.write_text(render(path.read_text(encoding="utf-8"), context), encoding="utf-8")
            except UnicodeDecodeError:
                continue


def _pack_requires(name: str) -> list[str]:
    manifest = PACKS_ROOT / name / "pack.toml"
    if not manifest.is_file():
        raise SystemExit(
            f"未知能力包：{name}（可用：{', '.join(sorted(p.name for p in PACKS_ROOT.iterdir() if p.is_dir()))}）"
        )
    data = tomllib.loads(manifest.read_text(encoding="utf-8"))
    return [str(item) for item in data.get("requires", [])]


def resolve_packs(names: list[str]) -> list[str]:
    """按依赖顺序展开能力包（被依赖的先装）。"""
    resolved: list[str] = []

    def visit(name: str) -> None:
        if name in resolved:
            return
        for dependency in _pack_requires(name):
            visit(dependency)
        resolved.append(name)

    for name in names:
        visit(name)
    return resolved


def copy_pack(name: str, destination: Path, context: dict[str, str]) -> None:
    source_root = PACKS_ROOT / name / "files"
    if not source_root.is_dir():
        return
    for source in source_root.rglob("*"):
        if source.is_dir():
            continue
        relative = source.relative_to(source_root)
        target = destination
        for part in relative.parts:
            target = target / render(part, context)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(render(source.read_text(encoding="utf-8"), context), encoding="utf-8")


def collect_extras(resolved: list[str]) -> dict[str, list[str]]:
    """收集选中能力包声明的 extras 依赖（去重，保持顺序）。"""
    extras: dict[str, list[str]] = {}
    for name in resolved:
        manifest = PACKS_ROOT / name / "pack.toml"
        data = tomllib.loads(manifest.read_text(encoding="utf-8"))
        for extra_name, deps in data.get("extras", {}).items():
            bucket = extras.setdefault(extra_name, [])
            for dep in deps:
                if dep not in bucket:
                    bucket.append(dep)
    return extras


def merge_extras(destination: Path, extras: dict[str, list[str]]) -> None:
    """把能力包的 extras 依赖注入生成项目 pyproject 的 [project.optional-dependencies]。

    生成器保持零第三方依赖，故用字符串插入而非 tomli-w。pyproject 此时已渲染占位符。
    """
    if not extras:
        return
    pyproject = destination / "pyproject.toml"
    text = pyproject.read_text(encoding="utf-8")
    lines: list[str] = []
    for name, deps in extras.items():
        lines.append(f"{name} = {json.dumps(deps)}")
    block = "\n".join(lines) + "\n"
    marker = "[project.optional-dependencies]\n"
    if marker not in text:
        raise SystemExit(
            "pyproject.toml 缺少 [project.optional-dependencies] 段，无法注入能力包依赖"
        )
    text = text.replace(marker, marker + block, 1)
    pyproject.write_text(text, encoding="utf-8")


def copy_contracts(destination: Path) -> None:
    """把冻结契约复制到项目，供能力包运行时校验。"""
    target = destination / "contracts"
    if target.exists():
        shutil.rmtree(target)
    shutil.copytree(CONTRACTS_DIR, target)


def inject_laws(destination: Path) -> None:
    """把基本法三份规范复制到生成项目（自包含，入口引用本地路径才有效）。

    只复制 01/02/03 正文，不复制 _incubator（候选区只在工厂根）和 templates（按档位注入）。
    """
    target = destination / "laws"
    target.mkdir(parents=True, exist_ok=True)
    for name in ("01-agent.md", "02-framework.md", "03-governance.md"):
        shutil.copyfile(LAWS_DIR / name, target / name)


def inject_agent_entrypoints(destination: Path, context: dict[str, str]) -> None:
    """把核心纪律注入各智能体入口文件，并引导读 laws/ 全文。

    入口不塞规范全文（避免双份维护），只放核心精简版 + 引导。
    """
    project_name = context["project_name"]
    generated_at = context["generated_at"]
    source_note = (
        f"由 project-factory 于 {generated_at} 注入。权威源：project-factory/laws/。"
        "要改规范去改工厂根 laws/，重新生成即同步；不要在本项目直接改。"
    )

    # AGENTS.md：通用入口，多数智能体（Codex/Trae/Copilot 等）自动读
    (destination / "AGENTS.md").write_text(
        f"# {project_name} · 项目纪律\n\n> {source_note}\n\n---\n\n{CORE_RULES}",
        encoding="utf-8",
    )

    # CLAUDE.md：Claude Code 专属
    (destination / "CLAUDE.md").write_text(
        f"# {project_name} · Claude Code 纪律\n\n"
        f"> 你是 Claude Code，在本项目干活必须遵守以下纪律。\n"
        f"> {source_note}\n\n---\n\n{CORE_RULES}",
        encoding="utf-8",
    )

    # .trae/rules：Trae 专属，放更精简版（Trae 规则文件不宜过长）
    trae_dir = destination / ".trae" / "rules"
    trae_dir.mkdir(parents=True, exist_ok=True)
    trae_slim = "\n".join(
        line
        for line in CORE_RULES.splitlines()
        if line[:2] in {"1.", "2.", "3.", "4.", "5.", "6.", "7."}
    )
    (trae_dir / "project_rules.md").write_text(
        f"# {project_name} · Trae 规则\n\n"
        f"> 由 project-factory 于 {generated_at} 注入。完整规范见项目根 laws/01-agent.md。\n\n"
        f"{trae_slim}",
        encoding="utf-8",
    )


def inject_governance(destination: Path, tier: str, context: dict[str, str]) -> None:
    """按档位注入治理产物：看板 / 项目室 / 文档骨架。

    laws/ 三份规范所有档位都注入（在 inject_laws）；这里按 tier 决定额外治理产物。
    S 档不注入额外治理产物；M 档注入看板；L 档再加项目室与文档骨架。
    """
    if tier == "S":
        return

    templates = LAWS_DIR / "templates"

    # M/L 档：根目录看板 TASKS.md
    kanban = templates / "kanban.md"
    if kanban.is_file():
        (destination / "TASKS.md").write_text(kanban.read_text(encoding="utf-8"), encoding="utf-8")

    if tier != "L":
        return

    # L 档：docs/ 放文档骨架，project-room/ 建五过程目录
    docs = destination / "docs"
    docs.mkdir(parents=True, exist_ok=True)
    for name in ("prd.md", "cr.md", "charter.md"):
        src = templates / name
        if src.is_file():
            (docs / name).write_text(src.read_text(encoding="utf-8"), encoding="utf-8")

    room = destination / "project-room"
    for sub in ("01-initiation", "02-planning", "03-executing", "04-monitoring", "05-closing"):
        (room / sub).mkdir(parents=True, exist_ok=True)
    # L 档：质量看板注入 04-monitoring（纳入门禁校验）
    qb = templates / "quality-board.md"
    if qb.is_file():
        (room / "04-monitoring" / "quality-board.md").write_text(
            qb.read_text(encoding="utf-8"), encoding="utf-8"
        )
    (room / "README.md").write_text(
        "# 项目室档案\n\n"
        "按五大过程组归档：01 启动 / 02 规划 / 03 执行 / 04 监控 / 05 收尾。\n"
        "管理规范见项目根 laws/03-governance.md。\n",
        encoding="utf-8",
    )


def inject_agent_charter(destination: Path, context: dict[str, str], resolved: list[str]) -> None:
    """若选了智能体能力包，在宪章注入六支柱声明。"""
    if not (set(resolved) & AGENT_PACKS):
        return
    charter = destination / "PROJECT_CONSTITUTION.md"
    text = charter.read_text(encoding="utf-8")
    agent_section = (
        "\n## 智能体六支柱继承（本项目为智能体项目）\n\n"
        "本项目叠加了智能体能力包，继承 project-factory 智能体六支柱：\n\n"
        "1. 约束 constraint —— 工具白名单、schema 校验、审批闸\n"
        "2. 记忆 memory —— 热冷分层、scope、检索、整理\n"
        "3. 沉淀与进化 learning —— 技能文件化、纠错触发、学习循环\n"
        "4. 评估与上岗 evaluation —— 经验验证合格后才能上岗\n"
        "5. 可观测与审计 observability —— 统一事件、轨迹、审计\n"
        "6. 上下文与编排 context —— 上下文工程、任务编排、模型路由\n\n"
        f"已启用能力包：{', '.join(resolved)}\n\n"
        "数据契约见项目根 contracts/ 目录；行为/框架/管理规范见项目根 laws/。\n"
    )
    charter.write_text(text.rstrip() + "\n" + agent_section, encoding="utf-8")


def generate(args: argparse.Namespace) -> Path:
    context = build_context(args)
    destination = Path(args.out).resolve() / context["project_slug"]
    if destination.exists():
        raise SystemExit(f"目标已存在：{destination}")

    render_tree(destination, context)

    requested = [item.strip() for item in getattr(args, "packs", "").split(",") if item.strip()]
    resolved = resolve_packs(requested)
    for pack_name in resolved:
        copy_pack(pack_name, destination, context)
    extras = collect_extras(resolved)
    merge_extras(destination, extras)

    copy_contracts(destination)
    inject_laws(destination)
    inject_agent_entrypoints(destination, context)
    inject_governance(destination, context["tier"], context)
    inject_agent_charter(destination, context, resolved)

    if context["init_git"] == "y":
        subprocess.run(["git", "init"], cwd=destination, check=True, capture_output=True)
        subprocess.run(["git", "add", "."], cwd=destination, check=True, capture_output=True)

    kind = "智能体" if (set(resolved) & AGENT_PACKS) else "普通"
    print(f"已生成 {kind}项目（档位 {context['tier']} / 级别 {context['grade']}）：{destination}")
    print(f"能力包：{', '.join(resolved) if resolved else '（仅骨架）'}")
    print("下一步：")
    print(f"  cd {destination}")
    install_target = ".[" + ",".join(["dev", *extras]) + "]"
    print("  python -m venv .venv ; .venv\\Scripts\\activate")
    print(f'  pip install -e "{install_target}"')
    print("  python scripts/check.py   # 门禁，必须全绿")
    return destination


def main() -> None:
    parser = argparse.ArgumentParser(description="project-factory：生成自带纪律的新项目")
    parser.add_argument("--name", default="", help="项目名，如 邮件智能体")
    parser.add_argument("--description", default="", help="一句话说明")
    parser.add_argument("--out", default=".", help="生成到哪个目录")
    parser.add_argument("--packs", default="", help="逗号分隔的能力包，如 memory,constraint")
    parser.add_argument("--git", action="store_true", help="初始化 git 仓库")
    parser.add_argument(
        "--tier",
        default="M",
        choices=["S", "M", "L"],
        help="项目档位：S 小任务 / M 中等 / L 大项目（决定治理产物注入多少）",
    )
    parser.add_argument(
        "--grade",
        default="C",
        choices=["A", "B", "C"],
        help="项目级别：A 客户交付 / B 内部重要 / C 内部实验（决定闸口严格度）",
    )
    parser.add_argument("--no-input", action="store_true", help="不交互，使用默认值")
    args = parser.parse_args()

    if not args.name and not args.no_input:
        args.name = input("项目名: ").strip() or "my-project"
    if not args.description and not args.no_input:
        args.description = input("一句话说明: ").strip() or "一句话说明这个项目做什么"

    generate(args)


if __name__ == "__main__":
    main()
