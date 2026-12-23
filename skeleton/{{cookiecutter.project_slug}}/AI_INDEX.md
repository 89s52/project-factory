# {{cookiecutter.project_name}}

> {{cookiecutter.project_short_description}}

## 导航（开工必读，按此顺序）

1. 本文件（AI_INDEX）—— 了解项目全貌与入口
2. `laws/` 三块规范 —— `01-agent.md`（智能体行为）、`02-framework.md`（框架工程）、`03-governance.md`（项目管理）
3. `PROJECT_CONSTITUTION.md` —— 本项目宪章（档位、级别、覆盖声明）
4. 任务看板（M/L 档在根目录 `TASKS.md`；S 档无看板）—— 认领任务
5. 目标模块 → `LAYOUT.md`（涉契约时）
6. 跑 `python scripts/check.py` 确认基线绿，才改代码

## 项目概况

- 生成时间：{{cookiecutter.generated_at}}（由 project-factory 生成）
- 档位：{{cookiecutter.tier}}（S 小任务 / M 中等 / L 大项目）
- 级别：{{cookiecutter.grade}}（A 客户交付 / B 内部重要 / C 内部实验）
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
| 采用 project-factory 骨架 + 基本法 | 统一纪律 | {{cookiecutter.generated_at}} |

## 当前阶段状态

> 状态：待启动 / 进行中 / 已完成。每次状态变更同步更新此处与看板。

- 当前阶段：
- 看板位置：

## 工作规范

本项目所有智能体必须遵守 `laws/` 三块规范（入口文件 AGENTS.md / CLAUDE.md / .trae 含核心纪律引导）。规范是冻结契约，不得私改；改进建议投 project-factory/laws/_incubator/。

## 流程打卡工具

开发任务按 `laws/01-agent.md` 七步打卡，用 `scripts/flow.py` 自动验证真实事件后打勾，防止凭空造假：

- `python scripts/flow.py init <TASK-ID>`：新建 `flow-<TASK-ID>.md`
- `python scripts/flow.py tick <步> [--artifact 路径] [--note 留痕]`：校验通过才打勾（跳步 / 未切对应分支 / 门禁未绿会被拒绝）
- `python scripts/flow.py status`：只读查看打卡进度

`<步>` 接受数字 1-7 或别名（需求/范围/任务/分支/进度/质量/收尾）。`scripts/check.py` 会硬卡打卡合规。
