# {{cookiecutter.project_name}}

> {{cookiecutter.project_short_description}}

新会话最小阅读清单：先读本文件 → PROJECT_CONSTITUTION.md → 目标模块 → LAYOUT.md（涉契约时）。

## 项目概况

- 生成时间：{{cookiecutter.generated_at}}（由 project-factory 生成）
- 项目类型：由所选能力包决定，见 PROJECT_CONSTITUTION.md
- 数据契约：contracts/ 目录（冻结，改前走变更）

## 模块清单

| 模块 | 职责 | 入口 |
|---|---|---|
| {{cookiecutter.project_slug}} | 主包 | src/{{cookiecutter.project_slug}}/cli.py |

> 开工后随代码逐行更新本表。模块 id 与 manifest、README 三处一致。

## 决策索引

| 决策 | 依据 | 日期 |
|---|---|---|
| 采用 project-factory 骨架 | 统一纪律 | {{cookiecutter.generated_at}} |

## 工作规范

本项目所有智能体（Claude Code / Codex / Trae 等）必须遵守根目录 AGENTS.md 中的统一铁律。
进场顺序：读本文件 → 看看板 → 跑 `python scripts/check.py` 确认基线 → 才改代码。
