# 流程打卡 · TASK-008

> 任务级流程打卡记录。每步完成后打勾 + 填日期 + 写产物。门禁 `scripts/check.py` 硬卡跳步。
> 格式机器可解析，勿改结构（为自动化留接口）。规范见 `laws/01-agent.md` §开发闭环七步打卡。
> S 档项目只要求第 4 步（起分支）和第 7 步（收尾），其余可留空不打勾。

状态：进行中
分支：feature-TASK-008-error-code-contract

## 打卡

- [x] 1. 需求分析 — 产物：对比 pm-constitution 错误码枚举 + pm-suite 多租户，评估是否入基本法（对话 2026-12-24） —
- [x] 2. 范围确认 — 产物：范围已确认（对话 2026-12-24）：错误码进基本法+骨架，多租户只记 _incubator —
- [x] 3. 任务分解 — 产物：TASKS.md（TASK-008） —
- [x] 4. 起分支   — 产物：feature-TASK-008-error-code-contract —
- [x] 5. 进度     — 产物：errors.py 升级 + test_errors.py + 02-framework v1.2 + 2 份 _incubator（2026-12-24） —
- [x] 6. 质量     — 产物：self_test 11 场景全绿（errors.py 各场景 100% 覆盖，plain 覆盖率回升至 ~95%，测试数 +19）；工厂 ruff/format/mypy 全绿（2026-12-24） —
- [x] 7. 收尾     — 产物：验收通过（11 场景全绿零退化）+ 复盘（str-Enum 的 __str__ 行为 / isort order_by_type 两坑已记录）+ 本地 commit（2026-12-24，未 push） —
