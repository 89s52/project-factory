# 框架与工程规范（02-framework）

> 基本法之一。管项目长什么样、目录怎么定、架构怎么分层、能力怎么解耦。
> 权威源：`project-factory/laws/02-framework.md`。本文件冻结级，AI 不得私改。

## 三层结构

```
基本法层（project-factory/laws/）   管"必须怎么做、禁止怎么做"——法律，冻结
        ↑ 引用，不复制
母版层（project-factory 生成器）     管"怎么一键得到"——生成器 + 骨架 + 能力包
        ↓ 生成
项目层（生成出来的每个项目）         继承基本法，叠加能力包，写业务
```

法层管方向，母版层管落地，项目层管内容。三层各干各的，不混写。`pm-constitution` 保留为历史参考，不再是权威源。

## 项目判档（决定治理产物注入多少）

生成项目时用 `--tier` 选档位：

- **S 档**：单次会话能完成的小任务。只注入 AI_INDEX + README，不堆管理文档。
- **M 档**：多会话、单模块。注入七件套 + 看板 `TASKS.md`。
- **L 档**：多模块、长期演进。注入七件套 + 完整治理产物（PRD / project-room 五过程目录 / CR 模板）。

用 `--grade` 选级别（决定闸口严格度，见 03-governance）：A 客户交付/要审查；B 内部重要；C 内部实验。

## 单骨架 + 按需能力包

所有项目共用一个骨架（`skeleton/`），差异靠能力包叠加。不维护多套母版，避免漂移。

骨架 = 所有项目都必须有的东西：基本法入口、治理四件套、质量门禁。一个项目是普通服务还是智能体还是两者都有，靠 `--packs` 选什么能力包决定，骨架本身不预设项目类型。

## 能力包解耦（硬规矩）

能力包是可插拔单元，之间禁止互相 import 或函数调用。通信只走两条路：

1. 数据契约（`contracts/` 里的 JSON schema）——你产出的数据长什么样，我按这个读。
2. 事件流（统一 event schema）——你发了什么事件，我订阅。

能力包的依赖（`requires`）只声明"我需要哪些契约或事件"，不声明"我要调用哪个包的代码"。换一个包的实现不影响其他包；加一个包不需要改已有包。

唯一例外是**组合根（宿主装配层）**：它是唯一允许 import 多个能力包的地方，负责把 Context + Loader + 各能力包装配成可运行进程（见下文「宿主装配层」）。组合根本身不是能力包，不被其他包 import。

## 能力包装配契约（声明式，消灭宿主硬编码）

每个能力包在自身目录放 `manifest.toml`（声明 `id` / `entry_point` / `requires` / `provides` / `protected`），提供 `apply(ctx)` 作为唯一装配入口。宿主（组合根）只做：建 Context → 注册共享服务 → `PluginLoader().discover(root).setup(ctx)`，按依赖拓扑自动装配。

- 包间零 import，只通过 Context（服务注册表 + 事件总线）通信。
- 加新能力包不动宿主一行代码；依赖关系静态可见可校验；生产可 disable 不 remove。
- Context 内部组合（非继承）EventBus，对外委托 `emit/on`；`subscribe` 接收 duck-typed bus（只需实现 `subscribe/publish`），无需重写调用方。

## 宿主装配层（组合根 / Composition Root）

内核刻意保持纯（不掺业务运行时），但"纯内核 + 分散能力包"之间必须有一层把它们装配起来——否则生成项目只有裸入口、不能直接跑。这一层就是组合根（骨架 `app.bootstrap()`）。

- 组合根是唯一允许多包 import 的地方，负责：建 Context → 注册内核基础设施服务（带重放）→ `Loader.discover + setup` → 注入持久化 bus → 接 fastapi / queue / worker → 启动读禁用清单。
- 不进内核（内核保持纯），也不塞进某个能力包（包间不许互 import）；是骨架的薄装配根。纯库项目不需要，不强制所有项目都有。

## 架构分层

项目内部分三层，禁止跨层调用：

- 业务域层：面向用户的价值交付（报价、订单、报表），不直接碰底层资源。
- 服务域层：跨业务复用的能力（记忆、评估、事件总线），对业务域提供服务，不反向依赖业务。
- 系统域层：基础设施（存储、网络、配置），只对上提供抽象，不感知业务。

依赖方向单向向下：业务域 → 服务域 → 系统域。底层不知道上层存在。

## 三条红线

1. 架构拍板权在人：分层、技术选型、契约变更由人决定，AI 不得自行改架构。
2. 破坏兼容性必须显式审批：改 schema、改入口签名、删能力，要走变更说明。
3. 代码与文档不一致时以代码为准，但必须立即补文档——不许文档撒谎。

## 软硬约束双保险

纯提示词做不到的硬约束（字符上限、改前备份、schema 校验、安全扫描、门禁拦截），必须由代码兜底，不能靠模型自觉。

- 规范（`laws/`）是软约束，引导方向。
- 门禁脚本（`check.py`）、schema 校验、工具白名单是硬约束，代码级绕不过。
- 两者双保险：软约束引导方向，硬约束守住底线。

## 经验验证合格后才能上岗

智能体产出的技能、记忆、规范改进，不能直接生效。必须先过评测门槛，证明有用且不退化，才能从候选区转正。

人写的规范（`laws/` 正文、宪章、LAYOUT、契约）只读，智能体不得自动修改；智能体自己写的技能/记忆才可改。防止模型把人定的规矩悄悄改掉。

## 数据契约冻结，实现可替换

`contracts/` 里的 schema 是契约，锁死。结构不变，用什么实现（文件 / SQLite / 向量库）可换。

契约一改，依赖它的能力包全断，所以改契约必须显式说明影响范围，重新生成所有相关项目。

## 服务取用契约：inject 与 require

- `ctx.inject(name, default=None)`：缺服务返回 default（默认 None），不抛错——保证没装能力的纯库项目也能安全启动。
- `ctx.require(name)`：缺服务抛 `RuntimeError(f"服务未注册: {name}")`，明确指向该装哪个能力。调用方在"必须有"的场景用 `require`，不要用 `inject` 后调 None。
- 内核提供 `NullService`：缺能力时启动不报错、调用时报清晰错；调用方可按需 `ctx.inject("x", NullService())` 选择"启动宽松、调用显错"。

## 能力注册表（capabilities 静态总账 + 启动校验）

- `contracts/capabilities.toml` 是能力名唯一总账（机器可读，按 group 分组），只列基础设施级通用能力名；业务专属名留给各生成项目自己的 contracts。
- 插件 manifest 的 `provides` 只能取总账内的能力名；启动期 `PluginLoader.validate_provides` fail-fast，拼错或缺能力名在启动期就报错。
- 注意：manifest 的 `requires` 存的是**插件 id**（拓扑排序用），不是能力名，不校验。
- 总账是清单非冻结 schema，但改动需说明影响范围并全链路回归。

## 插件生命周期治理

- **禁用持久化**：`PluginLoader.disable/enable` 落盘到 `<state_dir>/disabled_plugins.json`（原子写 `.tmp + replace`），`setup` 前 `_apply_disabled` 回放，进程重启禁用不复活。`state_dir=None` 为内存模式（向后兼容）。
- **核心服务重放**：`register_core_service(registrar)` 既注册到当前 ctx，又存入重放列表；`setup` 重建 ctx 后先重放所有 registrar 再装插件，reload / 测试隔离重建不丢基础设施服务。
- **受保护插件**：manifest 声明 `protected = true`，`disable` 命中即拒绝（loader 层硬保护）；运行中禁禁用（busy 检查）由宿主治理层负责，loader 不感知 worker 状态。

## 事件可靠性：outbox 同事务

- 禁止"先写业务表 → 再发事件"。事件写入必须与业务写入**同事务**，崩溃不丢事件。
- storage 包提供 `Outbox`（复用调用方连接、同事务 INSERT）+ 重试/死信派发 + duck-typed `OutboxBus`（实现 EventBus 接口）。
- 内核 EventBus 接口保持稳定，组合根注入持久化 bus 实现；SQLAlchemy 仅出现在 storage 包 extras，不进内核。
- 与审计链互补：outbox 是待投递队列（面向业务事件分发），审计哈希链是只读历史（面向合规审计）。

## 审计证据：append-only 哈希链

- 审计日志必须可追溯、不可篡改：`h(n) = sha256(h(n-1) + record)`，写 `.ndjson`，只追加不修改。
- observability 包提供 `AuditChain.append/verify` + `FileAuditBus`（实现 EventBus 接口，`publish` 写哈希链）。
- `reset()` 只清内存，不清磁盘历史——审计不可抵赖。

## 队列契约：幂等键 + 按能力领取

- `push(payload, idempotency_key=None, capabilities=None)`：带 key 时同 topic 去重，重复提交返回已有 task_id 不重复入队。
- `claim(lease_seconds=60, capabilities=None)`：只领取 `task.capabilities ⊆ wanted` 的任务，支持多 worker 按能力分工。
- 参数均有默认值，向后兼容，现有调用不退化。

## 错误码契约：枚举化登记 + 可重试语义

- 所有业务异常必须继承 `AppError` 并携带登记过的错误码。骨架 `errors.py` 的 `ErrorCode(str, Enum)` 是错误码唯一注册表，新增错误码必须先在此登记一行，**禁止在业务代码里私造字符串错误码**。
- 每个错误码标注 `retryable`（`RETRYABLE_DEFAULT`）：可重试 = 瞬时故障（超时、传输失败），重试可能成功；不可重试 = 确定性失败（配置错、校验错、契约违反、未找到），重试无意义。
- `retryable` 是 outbox 派发器与 queue worker 重试决策的依据——不看异常类型猜，只看错误码标记。未登记的字符串码默认不可重试，避免无限重试。
- `ErrorCode` 继承 `str`，成员与字符串值相等，序列化与历史字符串比较（`.code == "E001"`）保持兼容；升级不破坏现有断言与调用。
- 基础设施级错误码登记在骨架 `errors.py`；项目专属业务码由各生成项目在自身子类/契约中扩展，不回灌母版。跨服务的错误码契约（多服务对齐）由各项目按需自建，母版不强制。

## 智能体六支柱（能力包的分组依据）

1. 约束 constraint —— 工具白名单、schema 契约、审批闸、沙箱
2. 记忆 memory —— 热冷分层、scope、检索、整理
3. 沉淀与进化 learning —— 技能文件化、纠错触发、学习循环
4. 评估与上岗 evaluation —— 评测集、上岗门槛、回归、回滚
5. 可观测与审计 observability —— 统一事件、轨迹、指标、审计
6. 上下文与编排 context —— 上下文工程、任务状态机、多智能体协作、模型路由

依赖关系：⑥是地基，①是护栏，②③是能力，④是质量守门，⑤是反馈回路。

## 生成项目必带的七件套

每个生成项目根目录必须有（S 档可精简为前两件）：

1. `README.md` —— 是什么、怎么跑、不做什么、接口契约、常见陷阱
2. `AI_INDEX.md` —— 唯一入口，导航到 laws/ 与各模块
3. `LAYOUT.md` —— 目录结构、数据契约、日志/错误码约定
4. `PROJECT_CONSTITUTION.md` —— 协作宪章：档位、分级、硬规则、覆盖声明
5. `CHANGELOG.md` —— 变更记录，append-only
6. `contracts/` —— 数据契约 schema（冻结）
7. `pyproject.toml` —— 依赖、工具配置、元数据

每份模板定强制章节，缺章节门禁报警。

## 质量门禁

提交前必须跑：ruff（lint+format）/ mypy / pytest + 覆盖率。全绿才可提交，CI 双重拦截。门禁脚本一条命令、退出码 0/非 0、失败点名。

## 模板文件质量保障

`skeleton/` 与 `packs/` 含 `{{cookiecutter}}` 占位符，被工厂 `pyproject.toml` 的 ruff/mypy 排除，工厂自身门禁抓不到模板内的格式/类型问题。模板质量只能靠**生成后跑门禁**（self_test 全量场景）覆盖。因此：

- 模板对可变长输入必须鲁棒：用户输入（如描述）渲染后不能超 88 字符；拆行时加 magic trailing comma 强制保持多行，避免短输入被重新合并回单行。
- mypy 对 `list[dict]` 做同值类型推断，混入非 str 值会整体退化成 `dict[str, object]` 导致字段访问报错；模板里显式标注 `list[dict[str, Any]]`。
- self_test 必须覆盖边界输入（长描述 / 特殊字符），不能只用常规短描述场景，否则输入相关缺陷会漏。

## 文档即接口

模块对外提供什么，靠 README 和 LAYOUT 说明，不靠口头。代码与文档不一致以代码为准，但必须立即补文档。

## 修订记录

| 版本 | 日期 | 变更 |
|---|---|---|
| v1.0 | 2026-12-23 | 初版：提炼合并自原 `DESIGN.md`、`pm-constitution/engineering-constitution.md`、`architecture-constitution.md`，去重重写；三层结构改为 project-factory 自身为基本法层 |
| v1.1 | 2026-12-24 | 变更单 TASK-007 批准（用户确认）：_incubator 12 条经验转正——能力包解耦补组合根例外；新增「能力包装配契约」「宿主装配层」「服务取用契约」「能力注册表」「插件生命周期治理」「事件可靠性 outbox」「审计哈希链」「队列契约」「模板文件质量保障」 |
| v1.2 | 2026-12-24 | 变更单 TASK-008 批准（用户确认）：新增「错误码契约」一节——错误码枚举化唯一登记（`ErrorCode` 注册表，禁止私造字符串码）+ `retryable` 可重试语义（outbox/queue 重试决策依据）。多租户经评估不进基本法内核，仅投 `_incubator` 留痕 |
