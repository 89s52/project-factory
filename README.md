# project-factory

> 所有新项目的**唯一基本法权威源**与生成入口。一条命令生成一个自带规矩纪律 + 统一内核 + 按需能力插件的项目。

## 这是什么

一个离线生成器 + 一套可复用能力包 + 一套基本法（`laws/`）。生成的项目自动具备：基本法规范、治理产物（按档位）、质量门禁、按需叠加的能力包（通用工程类 或 智能体六支柱），以及统一极简内核（Context 服务注册表 + 事件总线 + 声明式插件装配）。

## 快速开始

```bash
# 普通项目
python new_project.py --name "订单服务" --out D:\work --packs fastapi,storage --tier M

# 智能体项目
python new_project.py --name "邮件智能体" --out D:\work --packs memory,constraint --tier L --grade A
```

生成后跑门禁：

```bash
cd <项目目录>
python -m venv .venv
.venv\Scripts\activate
pip install -e ".[dev]"
python scripts/check.py
```

## 从这里开始读

完整说明、三层结构、设计红线、当前状态见 **[AI_INDEX.md](AI_INDEX.md)** —— 本仓库的唯一入口。

## 不做什么

- 不做 SaaS / 托管服务：纯离线生成器，生成后与本仓库无关。
- 不强制技术栈：能力包按需叠加，不用的不注入。
- 不替代项目自身文档：`laws/` 是规矩的权威源，生成项目的 README / LAYOUT 才是该项目的接口说明。
