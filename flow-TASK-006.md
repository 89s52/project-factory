# 流程打卡 · TASK-006

> 本任务为「内核与能力包生产治理增强」：把 stepcore / pm-bo / pm-kernel / pde 已验证的 9 项生产经验沉淀进 project-factory。多智能体并行实施，考核并行规范。
> 规范见 laws/01-agent.md §开发闭环七步打卡。9 项候选经验见 laws/_incubator/2026-12-24-*.md。

状态：进行中
分支：feature-TASK-006-production-hardening

## 打卡

- [x] 1. 需求分析 — 产物：四项目对比分析 + 9 项 _incubator 候选经验 — 2026-12-24
- [x] 2. 范围确认 — 产物：范围已确认（对话 2026-12-24，9 项全做 + 多智能体并行考核）— 2026-12-24
- [x] 3. 任务分解 — 产物：TASKS.md TASK-006（5 并行 agent + 收口）— 2026-12-24
- [x] 4. 起分支   — 产物：feature-TASK-006-production-hardening — 2026-12-24
- [x] 5. 进度     — 产物：5 子智能体并行完成 + 主控收口接线 + 宿主装配层 — 2026-12-24
- [x] 6. 质量     — 产物：self_test 11 场景全绿（覆盖率 93–95%），工厂 ruff/format/mypy 全绿 — 2026-12-24
- [x] 7. 收尾     — 产物：看板回写 + AI_INDEX 更新 + 本地 commit（未 push）— 2026-12-24

## 验收记录

- self_test：11 场景全部通过（plain/agent/eval/obs/ctx/learn/loop/eng 等），覆盖率 93.23%–95.44%，测试数只增不减。
- 工厂门禁：`python -m ruff check .` / `ruff format --check .` / `mypy` 三项全绿。
- 9 项经验全部落地（见下），无退化。

## 复盘（多智能体并行考核）

- **并行规范有效**：按"文件零重叠"切分 5 个 agent，A（内核 loader/context）、B（storage）、C（observability）、D（queue）、E（新建 capabilities 模块），全程无 Git 冲突。
- **收口价值**：各 agent 自验全绿但全量合并后暴露 2 个跨文件问题——① app.py 对可选包的静态 import 触发 mypy import-untyped（改用 importlib 修复）；② 骨架测试断言过死在带包场景失败（改宽松断言）。说明"各自绿 ≠ 合并绿"，主控全量回归不可省。
- **并发环境坑**：多 agent 并行 pip 写共享 site-packages 会产生临时 dist-info 残留（`eng-*` / `~-g-*`），导致偶发 OSError；重试即过。清理残留需用户授权（共享全局环境），未擅动。
- **设计修正**：E 的 validate_manifest 原同时校验 provides/requires，但 pf manifest 的 requires 存的是插件 id（拓扑用）不是能力名，收口时改为只校验 provides，避免误伤现有清单。
