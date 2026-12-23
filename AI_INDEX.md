# project-factory · 项目母版生成器

> 所有新项目的唯一标准入口。从这里生成，自带纪律，不再从零搭。

## 这是什么

一个离线生成器 + 一套可复用能力包。一条命令生成一个项目，自动具备：治理四件套、质量门禁、统一铁律、按需叠加的能力包（通用工程类 或 智能体六支柱）。

生成普通项目：`python new_project.py --name "订单服务" --out D:\work --packs fastapi,storage`

生成智能体项目：`python new_project.py --name "邮件智能体" --out D:\work --packs memory,constraint`

## 历史项目处置声明（重要）

本框架是从 2026-12-22 起的**唯一标准**。此前存在的项目（pm-bo、harness、hermes-harness、pm-kernel 等）**全部原样保留，不删除、不归档、不迁移**，但它们不再是标准，新项目不从它们继承。需要时可去参考、抄代码、对照做法，但不要把它们的结构或契约当作新项目的依据。老项目如需延续，用本框架全新重建。

## 三层结构

```
project-factory/
├── AI_INDEX.md        ← 你在这里
├── DESIGN.md          ← 设计原则：为什么这么分层、能力包怎么解耦
├── IRON_RULES.md      ← 统一铁律：所有项目、所有智能体必须遵守（权威源，唯一）
├── new_project.py     ← 生成器入口
├── self_test.py       ← 生成器自测（防模板腐烂）
├── contracts/         ← 冻结的数据契约（JSON schema，机器可校验）
├── skeleton/          ← 通用骨架：所有项目都有的部分（治理四件套 + 质量门禁 + 铁律注入）
└── packs/             ← 能力包：按需叠加，互不调用，靠契约通信
```

## 怎么读（按顺序）

1. 第一次接触：读本文件 → [DESIGN.md](DESIGN.md) → [IRON_RULES.md](IRON_RULES.md)
2. 要生成项目：读 [new_project.py](new_project.py) 顶部用法，或直接 `python new_project.py --help`
3. 要看能力包清单：进 [packs/](packs/)，每个包有 pack.toml 说明
4. 要看数据契约：进 [contracts/](contracts/)，改契约前先读其 README 的修订纪律
5. 要改铁律：只改 [IRON_RULES.md](IRON_RULES.md)，重新生成项目即同步；不要在各项目里各自改

## 设计红线（不可逾越）

1. 能力包之间禁止互相 import / 调用，只通过 contracts/ 里的契约和事件通信。
2. 铁律权威源只有 IRON_RULES.md 一份，各入口文件（AGENTS.md / CLAUDE.md / .trae）由生成器注入，不手写。
3. contracts/ 里的 schema 是冻结契约，改它必须显式说明影响范围，不得静默修改。
4. 生成的项目必须自带门禁（scripts/check.py + pre-commit + CI），门禁不绿不得合入。
5. 本框架自身也受自己的铁律约束——开发本框架时同样要守 IRON_RULES.md。

## 当前状态

已完成（self_test 八场景全绿验证，门禁跑通）：
- 骨架：治理四件套 + 质量门禁（ruff/mypy/pytest 覆盖率 80%）+ 铁律注入（AGENTS/CLAUDE/.trae）+ CI 工作流
- 智能体能力包（六支柱已全部落地）：constraint / memory / evaluation / observability / context / learning
- 学习闭环（事件流解耦，B）：骨架提供 EventBus，learning / evaluation / context 三包只靠事件通信、互不 import；task_fail / review → learning 产 candidate → evaluation 评测转正（无评测集则拒绝不上岗）→ context 召回注入。loop 场景端到端验证（56 测试全过，覆盖率 94%）
- 通用工程能力包：fastapi / storage / queue / worker / transport / plugin（迁移自旧模板，已适配新框架）
- 框架自身门禁：根 pyproject.toml + ruff/mypy，生成器脚本自身也守规矩
- 开发辅助：项目级 skill `.trae/skills/add-capability-pack`（新建能力包标准化流程，下次加包照着走）、`.trae/skills/project-handoff`（接手进场 + 收尾收口的强制流程检查清单）
- 铁律修订：`IRON_RULES.md` v1.1（收尾时主动提交本地 commit；推送远端仍需用户明确要求），生成项目重新生成即同步

待建：
- 统一极简内核 + 插件框架融合（方案已完成，待启动实施）：见 [TASKS.md](TASKS.md) TASK-001。内核能力取 metaproto、装配取 pm-bo、极简取 pde_engine，生成的项目将自带可装可卸的插件内核。现有 56 测试 + 8 场景门禁不退化。

智能体六支柱已全部落地。
