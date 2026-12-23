# 目录与契约（LAYOUT）

> 冻结契约。只管跨进程/跨模块的接口约定，不管内部实现。改本文件必须先写变更记录。

## 目录结构

```
{{cookiecutter.project_slug}}/
├── src/{{cookiecutter.project_slug}}/   主包源码
├── tests/                                测试
├── scripts/                              脚本（含门禁 check.py）
├── contracts/                            冻结数据契约（JSON schema）
├── laws/                                 基本法三份规范（01-agent/02-framework/03-governance）
├── context-snapshots/                    会话记忆
├── AGENTS.md                             智能体入口（核心纪律 + 引导 laws/）
├── CLAUDE.md                             Claude Code 入口
├── .trae/rules/                          Trae 规则
├── AI_INDEX.md                           唯一导航入口
├── PROJECT_CONSTITUTION.md               宪章与硬规则（冻结）
├── README.md                             接口卡
├── LAYOUT.md                             本文件（冻结）
├── CHANGELOG.md                          变更记录
├── TASKS.md                              进度看板（M/L 档；S 档无）
├── docs/                                 文档骨架（L 档：PRD/CR/章程）
├── project-room/                         项目室档案（L 档：01-05 过程）
└── pyproject.toml                        唯一配置源
```

## 数据契约

contracts/ 目录下的 JSON schema 是能力包之间通信的接口合同：

- memory.schema.json —— 记忆条目
- skill.schema.json —— 技能文件
- event.schema.json —— 统一事件
- usage.schema.json —— 使用记录

产出方按 schema 写，消费方按 schema 读。改 schema 影响所有依赖方，必须全链路回归。

## 日志与事件

- 事件日志 append-only，不修改不删除历史。
- 统一事件结构见 contracts/event.schema.json。

## 错误码

统一错误码定义在 src/{{cookiecutter.project_slug}}/errors.py，禁止散落硬编码。
