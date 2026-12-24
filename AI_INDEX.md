# project-factory · 基本法与项目母版生成器

> 所有新项目的**唯一基本法权威源**与生成入口。从这里生成，自带三块规范（智能体 / 框架 / 项目管理），不再从零搭。

## 这是什么

一个离线生成器 + 一套可复用能力包 + 一套基本法（`laws/`）。一条命令生成一个项目，自动具备：基本法规范、治理产物（按档位）、质量门禁、按需叠加的能力包（通用工程类 或 智能体六支柱）。

生成普通项目：`python new_project.py --name "订单服务" --out D:\work --packs fastapi,storage --tier M`

生成智能体项目：`python new_project.py --name "邮件智能体" --out D:\work --packs memory,constraint --tier L --grade A`

档位（`--tier`）：S 小任务 / M 中等 / L 大项目，决定注入多少治理产物。级别（`--grade`）：A 客户交付 / B 内部重要 / C 内部实验，决定闸口严格度。

## 基本法权威（重要）

本目录 `laws/` 是**唯一基本法权威源**，含：

- `laws/01-agent.md` —— 智能体行为规范
- `laws/02-framework.md` —— 框架与工程规范
- `laws/03-governance.md` —— 项目管理规范
- `laws/templates/` —— 治理产物骨架（PRD / CR / 章程 / 看板）
- `laws/_incubator/` —— 经验候选沉淀区（自由追加，转正需用户确认）

`laws/` 正文是冻结契约，AI 不得私改；改进投 `_incubator/`。`pm-constitution` 保留为历史参考，不再是权威源。

## 历史项目处置声明

本框架 2026-12-22 起为唯一标准；2026-12-23 起升格为唯一基本法权威源。此前存在的项目（pm-constitution、pm-bo、harness、metaproto、pde_engine 等）全部原样保留，不删除、不归档、不迁移，但不再是权威源，新项目不从它们继承。需要时可参考、抄经验，但不要把它们的结构或契约当作新项目依据。

## 三层结构

```
project-factory/
├── AI_INDEX.md        ← 你在这里（唯一入口）
├── laws/              ← 基本法：三块规范 + 模板 + 经验候选区（权威源）
├── new_project.py     ← 生成器入口（--tier/--grade 按档位注入）
├── self_test.py       ← 生成器自测（防模板腐烂）
├── contracts/         ← 冻结的数据契约（JSON schema，机器可校验）
├── skeleton/          ← 通用骨架：所有项目都有的部分（基本法入口 + 治理模板 + 质量门禁）
├── packs/             ← 能力包：按需叠加，互不调用，靠契约通信
└── TASKS.md           ← 任务看板
```

## 怎么读（按顺序）

1. 第一次接触：读本文件 → `laws/` 三块规范（01-agent / 02-framework / 03-governance）
2. 要生成项目：读 `new_project.py` 顶部用法，或 `python new_project.py --help`
3. 要看能力包清单：进 `packs/`，每个包有 pack.toml 说明
4. 要看数据契约：进 `contracts/`，改契约前先读其 README 的修订纪律
5. 要改规范：只改 `laws/` 正文，重新生成项目即同步；不要在各生成项目里各自改
6. 要沉淀经验：投 `laws/_incubator/`，评估合格经用户确认后转正

## 设计红线（不可逾越）

1. 能力包之间禁止互相 import / 调用，只通过 contracts/ 里的契约和事件通信。
2. 基本法权威源只有 `laws/` 一份；各入口文件（AGENTS.md / CLAUDE.md / .trae）由生成器注入核心纪律 + 引导 laws/，不手写全文。
3. contracts/ 里的 schema 是冻结契约，改它必须显式说明影响范围，不得静默修改。
4. `laws/` 正文是冻结契约，AI 不得私改；改进走 `_incubator/` 候选 → 用户确认 → 转正。
5. 生成的项目必须自带门禁（scripts/check.py + pre-commit + CI），门禁不绿不得合入。
6. 本框架自身也受自己的 laws/ 约束——开发本框架时同样要守 `01-agent.md`。

## 当前状态

已完成（self_test 11 场景全绿验证，门禁跑通）：

- 骨架：治理四件套 + 质量门禁（ruff/mypy/pytest 覆盖率 80%）+ 基本法入口注入（AGENTS/CLAUDE/.trae 引导 laws/）+ CI 工作流
- 智能体能力包（六支柱已全部落地）：constraint / memory / evaluation / observability / context / learning
- 学习闭环（事件流解耦，B）：loop 场景端到端验证（56 测试全过，覆盖率 94%）
- 通用工程能力包：fastapi / storage / queue / worker / transport / plugin
- 框架自身门禁：根 pyproject.toml + ruff/mypy
- 开发辅助：项目级 skill `.trae/skills/`

已完成（本轮，2026-12-23）：

- **TASK-002 基本法升格**：`laws/` 三块规范落地（01-agent / 02-framework / 03-governance，提炼合并自原 IRON_RULES/DESIGN 与 pm-constitution 诸法，全文重写不照搬）；生成器加 `--tier/--grade` 按档位注入治理产物（S 入口 / M +TASKS / L +docs+project-room）；生成项目注入 `laws/` 副本 + 入口引导；删除旧 IRON_RULES.md / DESIGN.md，入口统一由 AI_INDEX 引导；四份模板加厚定强制章节；建立 `_incubator` 经验沉淀回流机制。**验证：self_test 8 场景全绿无退化，工厂自身门禁 ruff/format/mypy 全绿。**
- **TASK-003 治理门禁强制 + 质量看板**：生成项目的 `scripts/check.py` 新增 `check_governance()`，按档位（读 `PROJECT_CONSTITUTION.md`）校验治理产物齐全——文件存在 + 必填章节标题，缺了门禁红不许合入；落地质量看板模板 `laws/templates/quality-board.md`（缺陷 / 评审 / 测试三栏，append-only），L 档生成即注入 `project-room/04-monitoring/` 并纳入校验。**验证：self_test 9 场景全绿（新增 gov_l L 档场景），原 8 场景零退化；负向断言确认缺文件被门禁拦截并报「治理产物」；工厂门禁 ruff/format/mypy 全绿。**
- **TASK-004 开发流程强制打卡**：`laws/01-agent.md` 把「进场顺序」升级为「开发闭环七步打卡」（需求分析→范围确认→任务分解→起分支→进度→质量→收尾），每任务一个独立 `flow-<TASK-ID>.md`（机器可解析格式），门禁硬卡跳步；`03-governance.md` 五过程组与七步对齐；新增打卡模板 `laws/templates/flow.md`；`check.py` 加 `check_task_flow()`（进行中不跳步、已完成必全勾，L 档校验产物存在）。多智能体并行各改各的 flow 文件，零冲突。**验证：self_test 10 场景全绿（新增 flow_m 场景，正负向断言通过），原 9 场景零退化；工厂门禁 ruff/format/mypy 全绿。**

- **TASK-001 统一极简内核 + 插件框架融合**：提炼工作区 5 个已落地内核项目（metaproto/step-quote、pm-bo、pde_engine）的最好经验，落地统一极简内核进生成骨架——新增 `skeleton/.../kernel/`（`context.py` 服务注册表+事件总线组合+可逆生命周期、`loader.py` PluginLoader 声明式装配、`services.py` 服务名常量）+ `tests/test_kernel.py`（34 测试，覆盖 context 全部分支与 loader 成功/错误分支）；`events.py` 补异常隔离（单 callback 抛错不影响其余）与 `subscribe()` 返回 disposer、新增 `reset()`；闭环三包（learning/evaluation/context）迁移为 `apply(ctx)` + `manifest.toml` 静态声明；`loop.py` 从硬编码 importlib 探测三包改为 PluginLoader 扫描，消灭包名硬编码。事件流走方案 B（append-only 会话日志 + EventBus），capability 走方案 A（manifest.toml 静态声明），包间零 import 靠 Context 通信。其余 9 个能力包（memory/constraint/observability/fastapi/storage/queue/worker/transport/plugin）评估为库/适配器性质，直接 import 使用，暂不 apply 化。**验证：self_test 11 场景全绿，测试数只增不减（每场景 +34 test_kernel），11 场景覆盖率全部高于基线（loop 94.37%→96.57%、plain 86.21%→97.18% 等），工厂门禁 ruff/format/mypy 全绿。**
- **TASK-005 流程打卡自动化打勾工具**：落地 `skeleton/.../scripts/flow.py`，根据真实事件自动在 `flow-<TASK-ID>.md` 打勾，不再靠 agent 手写 `[x]`；CLI 为主（`flow tick/status/init`），核心逻辑与 CLI 分离、预留 MCP 接口；`flow tick` 先校验客观事件真实发生（任务分解存在 / 已切分支 / 门禁绿 / 已 commit）才打勾，否则拒绝。**验证：self_test 11 场景全绿（新增 flow_auto 场景，正负向断言通过），原 10 场景零退化；工厂门禁 ruff/mypy 全绿。**
- **TASK-006 内核与能力包生产治理增强 + 多智能体并行考核（2026-12-24）**：对比 step-quote / pde-suite / pm-suite / pm-constitution 沉淀 9 项生产治理经验全部落地——①宿主装配层 `app.bootstrap()` 组合根（唯一允许多包 import 处）②禁用持久化到 `<state_dir>/disabled_plugins.json`（原子写，memory 模式向后兼容）③核心服务重放 `register_core_service()`（启动回放）④受保护插件 `Plugin.protected`（manifest 声明，禁用被拦）⑤`NullService` + `Context.require()` 缺失即抛 ⑥能力总账 `contracts/capabilities.toml` + 启动期 `validate_provides` fail-fast（仅校验 provides，requires 存插件 id 不校验）⑦storage 包 outbox 同事务（`Outbox` 复用调用方连接 + 重试/死信派发 + duck-typed `OutboxBus`，SQLAlchemy 仅出现在该包 extras）⑧observability 包审计哈希链持久化（`h(n)=sha256(h(n-1)+record)`，`.ndjson` append-only，reset 不清磁盘）⑨queue 包 `push` 幂等键去重 + `claim` 按能力领取。用 5 个并行子智能体（A 内核 / B storage / C observability / D queue / E 新建 capabilities 模块）按文件零重叠切分，无 Git 冲突；主控收口修复 2 个跨文件合并问题（app.py mypy import-untyped 改 importlib、骨架测试断言过死改宽松）。**验证：self_test 11 场景全绿，覆盖率 93.23%–95.44%，测试数只增不减；工厂门禁 ruff/format/mypy 全绿。9 份经验投 `laws/_incubator/` 待用户确认转正（laws 正文冻结未擅改）。**
- **TASK-007 _incubator 经验转正为基本法正式条款（2026-12-24）**：用户确认后，将 `laws/_incubator/` 下 12 份候选经验（9 份 TASK-006 生产治理 + 3 份 2026-12-23 模板/装配经验）并入冻结正文。全部 12 条归属 `laws/02-framework.md`（01-agent / 03-governance 已有相关条款，无重复需补），02-framework 升 v1.0→v1.1：能力包解耦补「组合根例外」条款；新增「能力包装配契约」「宿主装配层」「服务取用契约（inject/require）」「能力注册表」「插件生命周期治理（禁用持久化/核心服务重放/受保护插件）」「事件可靠性 outbox 同事务」「审计证据哈希链」「队列契约（幂等键+按能力领取）」「模板文件质量保障」共 9 节。12 份候选文件追加「已转正」标记、原文留痕不删。**验证：self_test 11 场景全绿零退化（生成项目注入 laws 副本后门禁不报红），工厂 ruff/format/mypy 全绿。未 push。**
- **TASK-008 统一错误码契约入基本法 + 多租户经验留痕（2026-12-24）**：对比 pm-constitution（统一错误码枚举）与 pm-suite（多租户）评估后落地——错误码契约是横切基线纪律，进基本法 + 骨架：`errors.py` 升级为 `ErrorCode(str, Enum)` 唯一注册表（禁止私造字符串码）+ `RETRYABLE_DEFAULT` 可重试语义（outbox/queue 重试决策依据）+ `ErrorCode.__str__` 返回短码值保持与历史 `.code == "E001"` 兼容；现有 4 个子类映射到枚举成员，各能力包现有调用零改动；新增 `tests/test_errors.py`（19 测试，errors.py 各场景 100% 覆盖）。`02-framework.md` 新增「错误码契约」一节，升 v1.1→v1.2（用户确认 = 变更单批准）。多租户经评估不进基本法内核（非所有项目需要 + 物理/逻辑多种隔离策略不该钦定），仅投 `laws/_incubator/` 留痕观察。**验证：self_test 11 场景全绿，覆盖率 93.62%–95.74%（errors.py 各场景 100%），测试数每场景 +19 只增不减；工厂门禁 ruff/format/mypy 全绿。未 push。**

待建：

（暂无）
