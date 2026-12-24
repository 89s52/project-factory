## 来源
- 来源项目：step-quote（stepcore/runtime/caps.py L16-25）/ project-factory
- 场景：stepcore 未安装能力返回 NullService，调用时抛明确的"能力未安装"错误；pf 的 `Context.inject` 缺服务返回 default（None），调用方调 None 抛 AttributeError，信息不友好。

## 经验
- 类型：改进建议
- 内容：
  1. **pf 现状**：`kernel/context.py` L43-45 `inject(name, default=None)` 缺服务返回 None。L44 注释明确写了"降级不抛错"——这是有意设计：没装能力的普通项目也能跑（loop.py 安全）。但代价是调用方写 `ctx.inject("quote").process(...)` 时，缺服务会抛 `AttributeError: 'NoneType' object has no attribute 'process'`，排查困难。
  2. **stepcore 做法**：`caps.py` 的 `NullService.__getattr__` 返回一个函数，调用时抛 `RuntimeError(f"能力未安装，调用 {name} 被拒绝")`。缺能力时系统照常启动，但一调用就报清晰错误。
  3. **pf 折中方案**（不破坏现有宽松设计）：
     - 保留 `inject(name, default=None)` 的默认 None 行为（向后兼容，普通项目安全）。
     - 新增 `Context.require(name)`：缺服务抛 `RuntimeError(f"服务未注册: {name}")`（比 resolve 的 KeyError 更友好，明确告诉调用方该装哪个能力）。
     - 内核提供 `NullService` 工具类（放 kernel/），调用方可按需 `ctx.inject("quote", NullService())` 选择"启动不报错、调用时报清晰错"。
     - `resolve` 已抛 KeyError，增强其错误信息即可。
  4. **边界**：进内核 context + 新增 kernel/nul_service.py（或并入 context.py），零第三方依赖。

## 建议
- 是否该固化进基本法：是（require 与 inject 的语义区分）
- 固化到哪一块：02-framework（服务取用契约）
- 提议人：AI（四项目对比复盘）
- 日期：2026-12-24

## 状态
- 已转正：2026-12-24，经用户确认并入 `laws/02-framework.md` v1.1（变更单 TASK-007）。候选原文留痕不删。