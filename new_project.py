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
IRON_RULES_FILE = FACTORY_ROOT / "IRON_RULES.md"
DEFAULTS_FILE = FACTORY_ROOT / "cookiecutter.json"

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


def inject_iron_rules(destination: Path, context: dict[str, str]) -> None:
    """把统一铁律注入各智能体入口文件。权威源仍是工厂根的 IRON_RULES.md。"""
    rules_text = IRON_RULES_FILE.read_text(encoding="utf-8")
    project_name = context["project_name"]
    generated_at = context["generated_at"]

    header = (
        f"# {project_name} · 项目纪律\n\n"
        f"> 由 project-factory 于 {generated_at} 注入。权威源：project-factory/IRON_RULES.md。\n"
        f"> 不要在本项目里直接改纪律；要改去改工厂根的 IRON_RULES.md，重新生成即同步。\n\n"
        f"---\n\n"
    )

    # AGENTS.md：通用入口，多数智能体（Codex/Trae/Copilot 等）自动读
    (destination / "AGENTS.md").write_text(header + rules_text, encoding="utf-8")

    # CLAUDE.md：Claude Code 专属
    claude_header = (
        f"# {project_name} · Claude Code 纪律\n\n"
        f"> 你是 Claude Code，在本项目干活必须遵守以下纪律。\n"
        f"> 由 project-factory 于 {generated_at} 注入，权威源：project-factory/IRON_RULES.md。\n\n"
        f"---\n\n"
    )
    (destination / "CLAUDE.md").write_text(claude_header + rules_text, encoding="utf-8")

    # .trae/rules：Trae 专属，放精简关键条款（Trae 规则文件不宜过长）
    trae_dir = destination / ".trae" / "rules"
    trae_dir.mkdir(parents=True, exist_ok=True)
    slim = _slim_rules(rules_text)
    (trae_dir / "project_rules.md").write_text(
        f"# {project_name} · Trae 规则\n\n"
        f"> 由 project-factory 于 {generated_at} 注入。完整铁律见项目根 AGENTS.md。\n\n"
        f"{slim}",
        encoding="utf-8",
    )


def _slim_rules(full: str) -> str:
    """从完整铁律抽取关键条款给 .trae（保留章节标题和前几条核心）。"""
    lines = full.splitlines()
    out: list[str] = []
    keep = False
    for line in lines:
        if line.startswith("## "):
            keep = True
            out.append(line)
            continue
        if keep and line.strip():
            out.append(line)
            if len(out) > 60:
                out.append("\n> （完整铁律见 AGENTS.md）")
                break
    return "\n".join(out)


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
        "数据契约见项目根 contracts/ 目录；铁律见 AGENTS.md。\n"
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
    inject_iron_rules(destination, context)
    inject_agent_charter(destination, context, resolved)

    if context["init_git"] == "y":
        subprocess.run(["git", "init"], cwd=destination, check=True, capture_output=True)
        subprocess.run(["git", "add", "."], cwd=destination, check=True, capture_output=True)

    kind = "智能体" if (set(resolved) & AGENT_PACKS) else "普通"
    print(f"已生成 {kind}项目：{destination}")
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
    parser.add_argument("--no-input", action="store_true", help="不交互，使用默认值")
    args = parser.parse_args()

    if not args.name and not args.no_input:
        args.name = input("项目名: ").strip() or "my-project"
    if not args.description and not args.no_input:
        args.description = input("一句话说明: ").strip() or "一句话说明这个项目做什么"

    generate(args)


if __name__ == "__main__":
    main()
