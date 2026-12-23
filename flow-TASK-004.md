# 流程打卡 · TASK-004

> 本文件为「开发闭环七步打卡」机制的示范：project-factory 自身开发 TASK-004 时按新流程打卡。
> 规范见 laws/01-agent.md §开发闭环七步打卡。

状态：已完成
分支：feature-TASK-004-flow-checklist

## 打卡

- [x] 1. 需求分析 — 产物：变更单 + laws/01-agent.md / 03-governance.md 现状调研 — 2026-12-23
- [x] 2. 范围确认 — 产物：范围已确认（对话 2026-12-23，变更单已批准）— 2026-12-23
- [x] 3. 任务分解 — 产物：TASKS.md TASK-004（阶段 0-6）— 2026-12-23
- [x] 4. 起分支   — 产物：feature-TASK-004-flow-checklist — 2026-12-23
- [x] 5. 进度     — 产物：laws 正文升级 + flow 模板 + check_task_flow + self_test 场景 — 2026-12-23
- [x] 6. 质量     — 产物：self_test 10 场景全绿 + 工厂门禁 ruff/format/mypy 全绿 — 2026-12-23
- [x] 7. 收尾     — 产物：验收通过 + 复盘（见下）+ commit + 经验回流 — 2026-12-23

## 复盘（经验回流候选）

- `skeleton/` 被 ruff 排除，模板文件（check.py）的格式问题工厂门禁抓不到，靠 self_test 全量生成后才暴露。教训：模板文件的格式/质量要靠「生成后跑门禁」覆盖，不能只靠工厂自身门禁。
- mypy 对 `list[dict]` 做同值类型推断：所有 value 都是 str 时推断为 `dict[str, str]`，一旦混入 bool（如 `flow_check: True`）就退化成 `dict[str, object]`，导致字段访问全报错。教训：测试场景表含混合类型字段时，显式标注 `list[dict[str, Any]]`。
