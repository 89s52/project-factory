# project-factory 任务看板

> 最小看板。登记进行中/待启动的任务。已落地的能力见 [AI_INDEX.md](AI_INDEX.md) 的"当前状态"。

---

## TASK-001：统一极简内核 + 插件框架融合

- **状态**：方案设计完成 ✅，**待启动实施**（用户将新建任务启动）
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
- **阶段 3**：其余能力包评估铺开
- **阶段 4**：全量门禁对比基线 + 回写 AI_INDEX

### 约束（新任务必须遵守）

- 不退化：测试数只增不减，端到端行为不变
- 包间零 import（DESIGN.md 红线 §1）
- contracts/ 冻结不动
- 零第三方依赖（内核只用标准库）
- 不主动 push git（本地 commit 等用户要求）

---

## 历史任务（已完成）

（见 [AI_INDEX.md](AI_INDEX.md) "当前状态"：骨架、六支柱、学习闭环 B、通用工程包、框架门禁、开发辅助 skill、铁律 v1.1）
