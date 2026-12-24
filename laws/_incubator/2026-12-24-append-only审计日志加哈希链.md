## 来源
- 来源项目：pm-suite/pm-kernel（packages/plugins/hybrid-orchestrator/src/pm_hybrid_orchestrator/audit.py）/ project-factory
- 场景：pm-kernel 的审计日志用哈希链 `h(n) = sha256(h(n-1) + record)`，只追加，可 verify 不可抵赖；pf 的 EventBus 事件列表是内存 append-only，无持久化、无哈希链。

## 经验
- 类型：好做法（pm-kernel 已验证，可低成本抄）
- 内容：
  1. **pf 现状**：`events.py` 的 `self.events` 是内存 list，append-only 但进程重启就没了，也没有防篡改。对于审计场景（谁在什么时候做了什么），这不够。
  2. **pm-kernel 做法（可抄，仅 53 行标准库）**：`audit.py` 的 `append(path, record)` 读链尾算 prev_hash，写 `{**record, prev_hash, hash}` 到 `.ndjson`；`verify(path)` 逐条重算 `sha256(prev + body)`，任何断裂/篡改返回 False。创世 prev 为全零。
  3. **pf 落地要点**：
     - 沉淀进 **observability 包**：提供 `AuditChain.append/verify` + 一个实现 EventBus 接口的持久化审计 bus（publish 时同时写哈希链）。
     - 或更轻量：作为 EventBus 的"持久化 sink"——内核 EventBus 维持内存接口，observability 包提供 `FileAuditBus` 包装器，组合根注入。
     - Context 已支持注入 bus，无需改内核。
  4. **与 outbox 的区别**：outbox 解决"事件不丢 + 可重试投递"（面向业务事件分发）；审计哈希链解决"事件不可篡改 + 可追溯"（面向合规审计）。两者互补，可同时存在——审计链是 append-only 只读历史，outbox 是待投递队列。

## 建议
- 是否该固化进基本法：是（审计可追溯是生产治理要求）
- 固化到哪一块：02-framework（审计证据契约）+ observability 包
- 提议人：AI（四项目对比复盘）
- 日期：2026-12-24

## 状态
- 已转正：2026-12-24，经用户确认并入 `laws/02-framework.md` v1.1（变更单 TASK-007）。候选原文留痕不删。