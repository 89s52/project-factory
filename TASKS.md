# project-factory 任务看板

> 最小看板。登记进行中/待启动的任务。已落地的能力见 [AI_INDEX.md](AI_INDEX.md) 的"当前状态"。

---

## TASK-001：统一极简内核 + 插件框架融合

- **状态**：**已完成** ✅（2026-12-23，本地 commit 未推送）
- **分支**：`feature-TASK-001-unified-kernel`
- **打卡**：[flow-TASK-001.md](flow-TASK-001.md)
- **发起**：2026-12-22
- **目标**：从工作区 5 个已落地内核项目（metaproto/step-quote、pm-bo、pde_engine）提炼最好经验，进化出统一极简内核，融合进 project-factory 生成骨架。生成的每个项目 = 规矩纪律 + 统一内核 + 能力插件。

### 本轮（约 100 轮）已完成

1. **调研盘点**：确认工作区里 5 个已落地的极简内核+插件项目（metaproto/step-quote、pm-bo、pde_engine），梳理各自内核能力与装配机制
2. **DSH 源码分析**：拉取 Cordis 框架源码（context/service/events/fiber）+ DSH 真实插件（time-context）+ 本地 `.dsh` 运行时配置，核实包间调用机制（服务注册表 / 5 种事件 / 可逆 effect / 声明式装配）
3. **提炼统一内核**：内核能力取 metaproto（最全），装配机制取 pm-bo（最全），极简原则取 pde_engine，思想取 DSH（不全搬）
4. **不退化确认**：现有 56 测试 + 8 场景门禁必须继续全绿；工作区 0 个成品基于 project-factory，无历史包袱
5. **边界确认**：只在 `project-factory/` 内改，不动其他任何项目

### 已确认决策

- 交付边界：在 project-factory 原基础上改，不新建独立项目，不动 metaproto/pm-bo/pde_engine/step-quote
- append-only 会话日志：走方案 B（内核只留 append-only 事件流接口，持久化作为可选能力包）
- capability 声明：走方案 A（manifest.toml 静态声明，不做运行时返回字典）
- 服务名：先代码常量集中管理（kernel/services.py），暂不入 contracts/ 冻结

### 产出文档（工作区根目录）

- [统一内核设计方案.md](file:///D:/Documents/Trae-CN/default/统一内核设计方案.md) — 内核本身怎么设计（单独版，14 条借鉴全覆盖）
- [统一内核框架融合方案.md](file:///D:/Documents/Trae-CN/default/统一内核框架融合方案.md) — 怎么实施（4 阶段）
- [改造后交付物说明.md](file:///D:/Documents/Trae-CN/default/改造后交付物说明.md) — 做完你会得到什么

### 下一步（新任务启动，从这里接）

按《统一内核框架融合方案.md》的阶段顺序：

- **阶段 0（先跑）**：干净环境跑 `python self_test.py` 全 8 场景，记录测试数 + 覆盖率 → 作为不退化基线（回填方案附录）
- **阶段 1**：落地内核（新增 `skeleton/.../kernel/` 3 文件 + `tests/test_kernel.py`；改 `events.py` 补异常隔离）→ 跑 test_events + test_kernel 全绿
- **阶段 2**：装配升级 + 闭环三包迁移（learning/evaluation/context 加 apply(ctx) + manifest.toml）→ test_loop 端到端全绿
- **阶段 3**：其余能力包评估铺开 → 结论：9 个包（memory/constraint/observability/fastapi/storage/queue/worker/transport/plugin）均为库/适配器性质，直接 import 使用、不通过事件总线协作、不需注册 ctx 服务，加 apply 会产生空壳，**暂不 apply 化**（符合"只改必要的"）。后续若有包需要订阅总线或注册服务，再单独加 manifest.toml+apply。
- **阶段 4**：全量门禁对比基线（已全绿、覆盖率全≥基线）+ 回写 AI_INDEX + 经验回流 + 本地 commit

### 约束（新任务必须遵守）

- 不退化：测试数只增不减，端到端行为不变
- 包间零 import（laws/02-framework.md 能力包解耦）
- contracts/ 冻结不动
- 零第三方依赖（内核只用标准库）
- 不主动 push git（本地 commit 等用户要求）

---

## TASK-002：升格为唯一基本法（规范收口 + 生成器接线）

- **状态**：**已完成** ✅（2026-12-23，本地 commit 未推送）
- **分支**：`feature-TASK-002-基本法升格`
- **发起**：2026-12-23
- **目标**：让 project-factory 成为唯一基本法权威源，承载三块规范（智能体 / 框架 / 项目管理），以后所有新项目生成即继承；旧规范 pm-constitution 降级为参考；基本法设计为活资产（候选区沉淀 + 正文冻结 + 用户确认才转正）。
- **交底文档**：[2026-12-23_project-factory升格为基本法-变更交底.md](file:///D:/Documents/Trae-CN/default/2026-12-23_project-factory升格为基本法-变更交底.md)（已拍板，决策结论见第九节）

### 实施阶段

- **阶段 0（已完成）**：交底定稿 + 回写决策结论；master 基线提交（86ebd9b）；切 feature 分支；登记本任务。
- **阶段 1（已完成）**：新建 `laws/` 三份规范（01-agent / 02-framework / 03-governance）+ `templates/`（5 骨架）+ `_incubator/`（候选沉淀区）；删除 `IRON_RULES.md` / `DESIGN.md`（回收站可恢复）；生成器自身设计并入 `AI_INDEX.md`。
- **阶段 2（已完成）**：改 `new_project.py` 注入逻辑（权威源→laws/，入口文件只注入核心纪律 + 引导，不塞全文）+ 加 `--tier/--grade` 档位注入（S/M/L 决定治理产物量级）；四份薄模板（AI_INDEX/README/PROJECT_CONSTITUTION/LAYOUT）加厚定强制章节。
- **阶段 3（已完成）**：`self_test.py` 全 8 场景回归通过，测试数/覆盖率与基线一致无退化（plain 14/86%、loop 56/94%、eng 91% 等）；档位 S/M/L 冒烟验证通过。
- **阶段 4（已完成）**：`AI_INDEX.md` 重写为唯一入口（声明基本法权威源、pm-constitution 降级参考、阅读顺序引导 laws/）；清理 7 处指向已删文件的断链引用；工厂自身门禁全绿（ruff/format/mypy）。

### 约束（必须遵守）

- 不退化：self_test 8 场景测试数只增不减，覆盖率不低于基线
- contracts/ 冻结不动；packs/ 能力包不动（TASK-001 内核融合另走）
- 删旧文件与改注入逻辑绑定同一阶段，不出现中间崩溃态
- `laws/` 正文冻结，AI 不得私改；`_incubator/` 可自由沉淀
- 不照搬 pm-constitution 原文，全部提炼重写
- 不主动 push git

---

## TASK-003：治理产物门禁强制 + 质量看板落地

- **状态**：**已完成** ✅（2026-12-23，本地 commit 未推送）
- **分支**：`feature-TASK-003-governance-enforcement`
- **发起**：2026-12-23
- **目标**：让生成项目的 `scripts/check.py` 按档位校验治理产物齐全（文件存在 + 必填章节标题），缺了门禁红、不许合入；同时落地质量看板模板（L 档 `project-room/04-monitoring/quality-board.md`）并纳入校验。
- **已拍板决策**：校验深度=文件存在+章节标题齐全；质量看板本次一起落地+纳入门禁；严格度只按 tier 不看 grade。

### 实施阶段

- **阶段 0（已完成）**：切分支 + 登记任务 + 跑基线门禁（全绿）。
- **阶段 1（已完成）**：新增 `laws/templates/quality-board.md`（缺陷 / 评审 / 测试三栏，append-only）。
- **阶段 2（已完成）**：`new_project.py` 的 `inject_governance` L 档注入 quality-board 到 `project-room/04-monitoring/`。
- **阶段 3（已完成）**：`skeleton/.../scripts/check.py` 加 `check_governance()`：读 `PROJECT_CONSTITUTION.md` 档位，按 tier 校验文件存在 + 必填章节标题。
- **阶段 4（已完成）**：self_test 验证不退化（原 8 场景全绿、数据与基线一致）+ 加 L 档场景（gov_l 齐全通过）+ 缺文件红门禁断言（删 docs/cr.md 被拦截，打印「治理产物」）。
- **阶段 5（已完成）**：工厂门禁绿（ruff/format/mypy）+ 回写看板 + 本地 commit（不 push）。

### 约束（必须遵守）

- 不退化：self_test 现有 8 场景测试数只增不减、必须继续全绿
- `laws/` 正文（01/02/03）冻结不动；只动 `laws/templates/`、`skeleton/`、`new_project.py`
- enforcement 规则只按 tier，不按 grade
- 必填章节校验用「标题存在」判定，不校验内容非空（已拍板）
- 不主动 push git

---

## TASK-004：开发流程强制打卡（七步闭环 + 并行支持）

- **状态**：**已完成** ✅（2026-12-23，本地 commit 未推送）
- **分支**：`feature-TASK-004-flow-checklist`
- **发起**：2026-12-23
- **变更单**：[开发流程强制打卡-变更单.md](file:///D:/Documents/Trae-CN/default/2026-12-23_开发流程强制打卡-变更单.md)（已批准，允许改 laws/ 冻结正文）
- **目标**：开发从启动到收尾强制七步打卡（需求分析→范围确认→任务分解→起分支→进度→质量→收尾），门禁硬卡跳步；每任务独立 flow 文件支持多智能体并行。
- **已拍板决策**：独立 flow 文件；S 档 2 步；硬卡；对话留痕即可；只按 tier。

### 实施阶段

- **阶段 0（已完成）**：立变更单获批准 + 切分支 + 基线门禁全绿。
- **阶段 1（已完成）**：改 `laws/01-agent.md` 正文——进场顺序扩展为七步打卡 + 并行约定（修订 v1.1）。
- **阶段 2（已完成）**：改 `laws/03-governance.md` 正文——五过程组对齐七步，看板指向 flow 文件（修订 v1.1）。
- **阶段 3（已完成）**：新增 `laws/templates/flow.md` 打卡模板。
- **阶段 4（已完成）**：改 `skeleton/.../scripts/check.py` 加 `check_task_flow()`（扫 flow-*.md，硬卡跳步/已完成必全勾，L 档校验产物存在）。
- **阶段 5（已完成）**：self_test 加 flow_m 场景（连续打勾通过 + 跳步拦截）；冒烟验证并行多任务隔离。
- **阶段 6（已完成）**：工厂门禁绿（修了 skeleton check.py 格式 + self_test 类型标注）+ 回写看板 + 本地 commit（不 push）。

### 约束（必须遵守）

- 不退化：self_test 现有 9 场景测试数只增不减、必须继续全绿
- `laws/` 正文改动已获变更单批准，按单执行不得超范围
- 不碰 `contracts/`、`packs/` 逻辑、`pm-constitution/`、`LAYOUT.md`、宪章
- 打卡格式必须机器可解析（为自动化留接口）
- 不主动 push git

---

## TASK-005：流程打卡自动化打勾工具

- **状态**：**已完成**（2026-12-23 启动，2026-12-23 完成）
- **分支**：`feature-TASK-005-flow-auto-tick`
- **打卡**：[flow-TASK-005.md](flow-TASK-005.md)
- **发起**：2026-12-23
- **目标**：开发一个工具，根据真实发生的事件**自动**在 `flow-<TASK-ID>.md` 上打勾，不再靠 agent 手动写 `[x]`——让"流程有没有走"由系统根据事件登记，无法造假。
- **前置依赖**：TASK-004 已完成（打卡格式定死、机器可解析；门禁校验已就位）。

### 已拍板决策（范围确认，对话 2026-12-23）

- 形态：CLI 为主（`flow tick <步>` / `flow status` / `flow init`），核心逻辑与 CLI 分离，预留 MCP 接口
- 防造假：验证式显式触发——`flow tick` 先校验客观事件真实发生才打勾，否则拒绝
- 投放：注入 skeleton，每个生成项目自带 `scripts/flow.py`
- 步骤覆盖：核心步骤硬校验（3 任务分解 / 4 起分支 / 6 质量 / 7 commit），1/2/5 为声明式留痕（无法客观验证对话真实性）
- 不改 `laws/` 正文、不改 `check.py` 校验逻辑、不动 `contracts/`；现有 flow 格式够用

### 实施阶段

- **阶段 0（已完成）**：进场基线（self_test 10 场景全绿 + 工厂门禁绿）；合入清理 TASK-002/003/004 到 master；范围确认拍板；起分支。
- **阶段 1**：实现 `skeleton/.../scripts/flow.py`（FlowFile 读写 + 各步 verifier + CLI，原子写，遵守格式契约）。
- **阶段 2**：生成项目 AI_INDEX.md 引导加一句 flow 用法。
- **阶段 3**：self_test 加 `flow_auto` 场景（正负向：顺序打勾通过、跳步/未切分支/门禁未绿被拒、check_task_flow 最终通过）。
- **阶段 4**：全量回归对比基线 + 工厂门禁绿 + 回写看板 + 经验回流 + 本地 commit。

### 约束（必须遵守）

- 不退化：self_test 现有 10 场景测试数只增不减、必须继续全绿
- 不改 `laws/` 正文、不改 `skeleton/.../scripts/check.py` 校验逻辑、不动 `contracts/`
- flow.py 只用标准库（零第三方依赖），核心逻辑与 CLI 分离（预留 MCP）
- 写入必须遵守现有 flow 格式（被 check_task_flow 的正则接受），原子写（.tmp + rename）
- 不主动 push git

---

## TASK-006：内核与能力包生产治理增强（9 项经验沉淀 + 多智能体并行考核）

- **状态**：**已完成**（2026-12-24 完成）
- **分支**：`feature-TASK-006-production-hardening`
- **打卡**：[flow-TASK-006.md](flow-TASK-006.md)
- **发起**：2026-12-24
- **目标**：对比 step-quote / pde-suite / pm-suite / pm-constitution 四个已落地项目，把 project-factory 缺失的 9 项生产治理经验沉淀进来（详见 `laws/_incubator/2026-12-24-*.md`），同时考核多智能体并行实施规范。
- **基线**：self_test 11 场景全绿、覆盖率达标；工厂门禁 ruff/format/mypy 全绿（2026-12-24 确认）。

### 9 项内容（按归属切分，文件零重叠原则）

1. **宿主装配层**（缺组合根，生成项目不可直接运行）—— 收口阶段由主控做（依赖前面所有新 API）
2. **插件禁用持久化**（loader 落盘 disabled_plugins.json）—— Agent A
3. **内核服务重放**（loader.register_core_service，ctx 重建后重放）—— Agent A
4. **保护插件 + 运行中禁禁用**（loader 白名单 + 宿主 busy 检查）—— Agent A（loader 部分）
5. **NullService 降级**（context.require + NullService 工具）—— Agent A
6. **capabilities.toml 静态总账 + 启动校验** —— Agent E
7. **outbox 同事务**（storage 包增强）—— Agent B
8. **审计哈希链持久化**（observability 包增强）—— Agent C
9. **queue 幂等键 + 按能力领取** —— Agent D

### 并行拆分（5 个 agent，文件零重叠）

- **Agent A（内核层）**：改 `skeleton/.../kernel/loader.py`（2/3/4 合并）+ `context.py`（5）+ `kernel/` 新增 NullService。同文件集中，不拆。
- **Agent B（storage 包）**：改 `packs/storage/`，加 outbox 表 + 同事务写 + dispatcher。依赖 EventBus 接口契约（主控先定）。
- **Agent C（observability 包）**：改 `packs/observability/`，加哈希链审计 + 持久化 bus 后端。依赖 EventBus 接口契约。
- **Agent D（queue 包）**：改 `packs/queue/`，push 加 idempotency_key、claim 加 capabilities 过滤。零外部依赖。
- **Agent E（能力注册表）**：新增 `contracts/capabilities.toml` 总账 + loader 启动校验。与 Agent A 都碰 loader，但 A 改生命周期方法、E 加校验方法，需协调（先 A 后 E，或 A 预留钩子）。

### 已拍板决策

- 内核保持纯，不倒退；运行时装配层是新增的"组合根"，不进内核。
- 能力包间不互相 import 的规矩不变；组合根（装配层）是唯一例外——需立变更单改 `laws/02-framework.md`（冻结正文），本任务先实现代码，转正条款走后续变更单。
- EventBus 接口先由主控稳定成契约，B/C 才能动手。
- 子智能体只改自己负责的代码 + 自己包的测试，**不动 TASKS.md / AI_INDEX.md / flow 文件**，收口由主控统一回写，避免并行冲突。
- 验证不退化：每个 agent 跑自己包的单测；最后主控跑全量 self_test 11 场景，要求测试数只增不减、覆盖率不低于基线、工厂门禁全绿。

### 约束（必须遵守）

- 不退化：self_test 现有 11 场景测试数只增不减、覆盖率不低于基线
- `laws/` 正文冻结不动（装配根例外条款本任务只写代码 + 投 _incubator，不改正文）
- `contracts/` 现有 schema 不动；新增 capabilities.toml 是清单非 schema
- 零第三方依赖进内核；outbox 依赖 SQLAlchemy 只进 storage 包
- 模板占位符 `{{cookiecutter}}` 的 ruff 盲区（B023/UP037）靠生成后 self_test 抓，子智能体写模板代码要注意
- 不主动 push git（本地 commit 等用户要求）

**完成记录**（2026-12-24）：
- 9 项经验全部落地：①宿主装配层 `app.bootstrap()` ②禁用持久化 `<state_dir>/disabled_plugins.json` ③服务重放 `register_core_service` ④受保护插件 `Plugin.protected` ⑤`NullService` + `Context.require` ⑥能力总账 `contracts/capabilities.toml` + 启动校验 ⑦outbox 同事务 ⑧审计哈希链持久化 ⑨queue 幂等键 + 按能力领取。
- 多智能体并行：A/B/C/D/E 五 agent 文件零重叠，无冲突；主控收口暴露并修复 2 个跨文件问题（app.py mypy import-untyped、骨架测试断言过死）。
- 质量：self_test 11 场景全绿（覆盖率 93.23%–95.44%，测试数只增不减），工厂 ruff/format/mypy 全绿；本地 commit，未 push。
- 待用户确认：9 份 `_incubator/` 经验转正为 laws 正文（laws/ 冻结，不擅改）；`site-packages` 残留清理需授权（共享全局环境，未擅动）。

---

## TASK-007：_incubator 经验转正为基本法正式条款

- **状态**：**已完成**（2026-12-24 完成）
- **分支**：`feature-TASK-007-laws-promotion`
- **打卡**：[flow-TASK-007.md](flow-TASK-007.md)
- **发起**：2026-12-24
- **目标**：用户确认后，把 `laws/_incubator/` 下 12 份候选经验（9 份 TASK-006 生产治理 + 3 份 2026-12-23 模板/装配经验）并入 `laws/` 正文，升版本号，候选留痕标记「已转正」。
- **依据**：12 份候选文件的「建议」字段（变更提案）+ 用户 2026-12-24 指令「把 laws/_incubator/ 下的经验转正为正式条款」。
- **范围**：仅改 `laws/02-framework.md`（12 条全部归属该文）+ 12 份候选文件加状态标记；不动 01-agent / 03-governance（已有相关条款）；不动代码。
- **约束**：
  - `laws/` 正文冻结，本任务是用户确认后的变更单执行，非私改。
  - 不删除候选文件，只追加「已转正」状态标记（留痕）。
  - 不主动 push；本地 commit 等用户要求。
  - 合并后必须 self_test 回归确认无退化（生成项目注入 laws 副本，加章节不触发门禁）。

**完成记录**（2026-12-24）：
- `laws/02-framework.md` 升 v1.0→v1.1，新增 9 节 + 能力包解耦补组合根例外，覆盖全部 12 条候选经验（01-agent / 03-governance 无重复需补，未动）。
- 12 份候选文件追加「已转正」标记，原文留痕未删。
- 质量：self_test 11 场景全绿零退化，工厂 ruff/format/mypy 全绿；本地 commit，未 push。

---

## TASK-008：统一错误码契约入基本法 + 多租户经验留痕

- **状态**：**已完成**（2026-12-24 完成）
- **分支**：`feature-TASK-008-error-code-contract`
- **打卡**：[flow-TASK-008.md](flow-TASK-008.md)
- **发起**：2026-12-24
- **目标**：用户对比发现 2 项重要缺口——① pm-constitution 的「统一错误码枚举」，② pm-suite 的「多租户」。经评估：错误码契约是横切基线纪律，进基本法 + 骨架代码；多租户是特定场景需求且有多种实现策略，先记 `_incubator` 经验，不进基本法内核。
- **依据**：用户 2026-12-24 指令「错误码枚举加进基本法，多租户先记为 incubator」（= 基本法正文改动的变更单批准）。
- **范围**：
  1. `skeleton/.../errors.py` 升级：`ErrorCode(str, Enum)` 唯一注册表 + `RETRYABLE_DEFAULT` 可重试语义；现有 `AppError/ConfigError/ContractError/ValidationError/NotFoundError` 子类映射到枚举成员，保持向后兼容（`str` Enum 成员与字符串值相等，`.code == "E001"` 断言不破）。
  2. `laws/02-framework.md` 新增「错误码契约」一节 + 升 v1.1→v1.2（用户已确认，属变更单执行）。
  3. 骨架新增 `tests/test_errors.py` 覆盖枚举唯一性 / retryable / 子类映射 / 字符串兼容。
  4. `laws/_incubator/` 投 2 份候选：错误码契约（留痕）+ 多租户作为可选装配模式（仅留痕，不实现不改正文）。
  5. 不动 packs/ 逻辑（errors.py 向后兼容，现有调用无需改）；不动 contracts/ 冻结；不加 error-codes.yaml（枚举即注册表，避免过度设计）。
- **约束**：
  - 不退化：self_test 11 场景测试数只增不减、覆盖率不低于基线、现有断言不破。
  - `laws/` 正文改动依据用户确认指令执行，不超范围。
  - 零第三方依赖（`enum` 是标准库）。
  - 不主动 push；本地 commit 等用户要求。

**完成记录（2026-12-24）**：
- 代码：骨架 `errors.py` 升级（`ErrorCode` 枚举注册表 + `RETRYABLE_DEFAULT` + `__str__` 返回短码值兼容历史字符串断言）；新增 `tests/test_errors.py`（19 测试，覆盖枚举唯一性 / retryable 语义 / 子类映射 / 字符串兼容 / `_resolve_code` 归一化，errors.py 各渲染场景 100% 覆盖）。现有 `ConfigError/ContractError/ValidationError/NotFoundError` 子类映射到枚举成员，各能力包调用零改动。
- 基本法：`laws/02-framework.md` 新增「错误码契约：枚举化登记 + 可重试语义」一节，v1.1→v1.2（依据用户 2026-12-24 确认 = 变更单批准）。
- 经验留痕：`laws/_incubator/` 投 2 份候选——错误码契约（已转正留痕）、多租户作为可选装配模式（已评估不进基本法内核，不实现，留痕观察）。
- 质量：self_test 11 场景全绿，覆盖率 93.62%–95.74%（errors.py 各场景 100%），测试数每场景 +19 只增不减；工厂 `ruff check` / `ruff format --check` / `mypy` 全绿。零退化。
- 踩坑记录：① ruff isort 默认 `order_by_type`，`from X import` 常量（全大写）排在类前，不是纯字母序；② Python 3.11 中 `class X(str, Enum)` 的 `str(member)` 默认返回 `"X.NAME"` 而非值，需覆盖 `__str__` 返回 `self.value` 才能与历史字符串 `code` 行为一致。
- 未 push。

---

## 待启动任务

（暂无）

---

## 历史任务（已完成）

（见 [AI_INDEX.md](AI_INDEX.md) "当前状态"：骨架、六支柱、学习闭环 B、通用工程包、框架门禁、开发辅助 skill、铁律 v1.1）
