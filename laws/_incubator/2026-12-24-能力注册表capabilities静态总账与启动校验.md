## 来源
- 来源项目：pde-suite（pde_engine/src/pde_engine/contracts/capabilities.toml）/ project-factory
- 场景：pde 有 `capabilities.toml` 作为能力名唯一注册表，启动期校验插件 manifest 的 provides 必须取自本表；pf 只有 `kernel/services.py` 里的代码常量，注释自己写了"待稳定后评估固化"。

## 经验
- 类型：改进建议
- 内容：
  1. **pf 现状**：`kernel/services.py` 把服务名写成 Python 常量（SKILLS_DIR / EXECUTOR / ACTOR 等），靠能力包 import 常量避免魔法字符串。但：(a) 没有"系统有哪些能力、谁提供"的静态总账；(b) 没有启动期校验——插件可以注册任意服务名，拼错了没人拦；(c) 注释自己写了"待稳定后评估固化为 contracts/services.md"。
  2. **pde 做法（可抄）**：`contracts/capabilities.toml` 列出全部能力名（steps / knowledge / tools 分组），注释写明"变更 = meta: + 同步 LAYOUT + 全链路回归"。manifest 的 `provides` 只能取自本表，启动期校验。
  3. **pf 落地要点**：
     - pf 是通用生成器，不能固化某业务的能力名。应只固化**通用能力名**（tasks / queue / store / auth / log / audit / bus 等基础设施级），业务专属名留给各生成项目自己的 contracts。
     - 形态：在 `kernel/` 旁或 `contracts/` 放 `capabilities.toml`（机器可读），启动期 `PluginLoader` 校验每个 manifest 声明的 provides / requires 都在总账里，缺了报错。
     - `services.py` 常量保留（供代码 import），但要从 capabilities.toml 生成或保持同步——避免两份真相。最简单：常量仍手写，capabilities.toml 作为校验总账，CI 检查两者一致。
  4. **边界**：进 kernel（校验逻辑）+ contracts/（总账文件）。总账文件不算冻结 schema（是清单），但改它要显式说明影响范围。

## 建议
- 是否该固化进基本法：是（时机到了，多个项目已验证能力名收敛）
- 固化到哪一块：02-framework（能力注册表契约）+ contracts（capabilities.toml 总账）
- 提议人：AI（四项目对比复盘）
- 日期：2026-12-24

## 状态
- 已转正：2026-12-24，经用户确认并入 `laws/02-framework.md` v1.1（变更单 TASK-007）。候选原文留痕不删。