---
name: project-handoff
description: 接手或收口 project-factory 及其生成项目时的强制流程检查清单，含进场三步和收口七步。Use when 开始新任务 接手项目 或任务完成要收尾合入时。Do not use for 具体能力包的实现细节。
---

# Project Handoff

接手（进场）和收口（收尾）的强制检查清单。权威源是 `laws/01-agent.md`（完整规范在 laws/ 三块），本文件只做对照清单，不替代规范原文；有出入以 laws/ 为准。

适用两种语境：
- **框架自身**（改生成器 / 骨架 / 能力包）：门禁 = 根目录 ruff + mypy + self_test
- **生成的项目**（在某个生成项目里干活）：门禁 = `python scripts/check.py`

## 进场（接手）—— 三步不得跳步

出处：`laws/01-agent.md`（进场顺序）

1. **第一动作只读 `AI_INDEX.md`**。禁止先列目录、全量 Glob、扫 `.venv` / `.git` / `node_modules`；找具体文件再定向检索。
2. **第二动作看任务看板 / 待办**，按编号认领第一条可执行任务；没有看板先建最小看板再开工。
3. **第三动作跑门禁，基线全绿才允许改代码**：
   - 框架自身：`python -m ruff check .` + `python -m ruff format --check .` + `python -m mypy new_project.py self_test.py`
   - 生成项目：`python scripts/check.py`（ruff / format / mypy / pytest，任一失败返回非 0）

生成项目新会话最小阅读顺序：`AI_INDEX.md` → `PROJECT_CONSTITUTION.md` → 目标模块 → `LAYOUT.md`（涉契约时）。

## 收口（收尾）—— 七项都满足才算完

1. **产物可判定**（§2）：有可判定验收标准；过对应 schema 校验才算完成；只做用户要求的事，不扩范围。
2. **范围碰红线停手**（§3 §8）：需求不清 / 缺 / 多 / 需改冻结契约 → 立即停手写变更说明，等确认。冻结契约 = 宪章 `PROJECT_CONSTITUTION.md`、目录契约 `LAYOUT.md`、`contracts/` 下 schema，不得直接改。
3. **落盘纪律**（§4）：写文件原子操作（先 `.tmp` 再 rename）；事件 / 审计日志 append-only；产物必须落盘并给可定位路径，不在对话里交付。
4. **门禁全绿**（§9）：ruff / format / mypy / pytest 全绿才可合入；单源文件 ≤500 行；测试可判定（退出码 0 / 非 0）；新增能力包后 `python self_test.py` 全场景绿 + 框架自身门禁绿。
5. **回写看板**（§10）：看板状态标「已完成」才能合入；本项目 `AI_INDEX.md` 的「当前状态」段即看板，每完成一项更新场景数 / 已完成列表 / 待建列表。
6. **汇报口径**（§7 §5）：L0 一句话结论 → L1 一屏纸（结果 + 文件位置 + 待拍板）→ L2 技术细节仅追问时给；给可定位路径；禁止把「机制存在」说成「已生效」，不粉饰。
7. **Git 收口**（§10 §6）：任务收尾时主动提交本地 commit（带前缀 `arch:` / `meta:` / `break:` / `feat:` / `fix:` / `docs:`）；`git push` 仅用户说「推 / 推送」才执行；合入 master 需看板已完成 + 门禁绿，先 `git rebase master` 再 `git merge --ff-only`；推送后确认 CI 绿；合入后删 feature 分支。不主动推送、不主动建文档。

## 设计红线（任何时候不可逾越，`AI_INDEX.md`）

1. 能力包间禁止互相 import / 调用，只靠 `contracts/` 契约和事件通信。
2. 基本法权威源只有 `laws/` 一份，入口文件由生成器注入核心纪律 + 引导 laws/，不手写全文。
3. `contracts/` schema 冻结，改必须说明影响范围，不得静默改。
4. 生成项目必须自带门禁，门禁不绿不得合入。
5. 框架自身开发也受 `laws/01-agent.md` 约束。
