---
name: add-capability-pack
description: 在 project-factory 新增能力包，按标准化流程完成 pack.toml 源码测试 探针 format 同步 self_test 加场景 回写 AI_INDEX。Use when 用户要求添加 新建或补齐一个能力包。Do not use for 修改已有能力包或骨架文件。
---

# Add Capability Pack

在 project-factory 新增一个能力包，每步验证通过才进下一步。禁止跳过探针 format 同步和门禁。

## 0. 进场（不得跳步）

1. 读 `AI_INDEX.md` 确认基线状态（场景数、已完成包、待建）。
2. 读 `laws/02-framework.md` 六支柱定义 + 目标契约 schema（`contracts/*.schema.json`）+ 一个相近的现有包作蓝本（memory / evaluation / observability / context / learning）。
3. 跑 `python self_test.py` 确认基线全绿，再动代码。

## 1. 收敛边界（先想清楚再写）

对用户说明三件事：
- 这个包解决什么问题，最小可用范围是什么
- 它消费 / 产出哪些契约（contracts/ 的 schema 或事件流）
- 它**不做什么**（避免过度设计）

硬规矩：
- 包间禁止互相 import / 调用，只靠 contracts/ 的 schema 和事件流通信
- `pack.toml` 的 `requires` 只声明依赖，不调依赖代码
- 冻结契约（`contracts/*.schema.json`）不得直接改，先立变更单经用户确认
- 不主动建文档、不推 git、不动老项目

## 2. 建包结构

标准结构：

```text
packs/<name>/
├── pack.toml                          # 必须；缺它生成器报"未知能力包"
└── files/
    ├── src/{{cookiecutter.project_slug}}/<name>/
    │   ├── __init__.py                # 导出公共 API
    │   └── <store|engine>.py          # 核心逻辑
    └── tests/test_<name>.py
```

- 数据目录（logs/ skills/ memories/ evals/ 等）放 `.gitkeep` 占位
- 需依赖时在 `pack.toml` 加 `[extras]` 段，生成器自动注入生成项目 pyproject 的 optional-dependencies
- 手检契约不用 jsonschema 运行时依赖，与现有包一致
- 验证失败返回 bool 跳过，不抛 ContractError（保持纯函数、易测）
- 模块级路径常量用 `Path(__file__).resolve().parents[3]`；公共函数接受可选参数覆盖该路径，便于测试用 tmp_path 注入

## 3. 写源码和测试

- 测试用 `tmp_path` 传参覆盖路径常量，不要 monkeypatch
- fixture 函数加 `# type: ignore[no-untyped-def]`
- 覆盖率目标 ≥80%，核心模块尽量 90%+

## 4. 探针 format 同步（必做，否则 ruff format --check 失败）

模板里 `{{cookiecutter.project_slug}}`（31 字符）渲染后变短，按占位符长度拆的行生成后会被 ruff 判定可合并。每次写完模板都要跑同步。

把下面脚本存成临时文件，只改 `NAME` 和 `PROBE` 两个变量，然后 `python - < 脚本` 或 here-string 执行：

```python
import pathlib, subprocess, sys

NAME = "observability"          # 能力包目录名
PROBE = "obs"                   # 探针项目短名（渲染后包名）
BASE = pathlib.Path(r"D:\Documents\Trae-CN\default\project-factory")
PROBE_ROOT = BASE / "_fmt_probe"

# 1. 生成探针
subprocess.run([
    "python", str(BASE / "new_project.py"),
    "--name", PROBE, "--out", str(PROBE_ROOT),
    "--packs", NAME, "--no-input",
], check=True, cwd=str(BASE))
probe = PROBE_ROOT / PROBE
gen_src = probe / "src" / PROBE / NAME
gen_test = probe / "tests" / f"test_{NAME}.py"

# 2. 收集生成的 .py（源码 + 测试），跑 ruff format
files = sorted(gen_src.glob("*.py")) + [gen_test]
subprocess.run(["python", "-m", "ruff", "format", *map(str, files)], check=True)

# 3. 把生成代码里的 PROBE. 替换回 {{cookiecutter.project_slug}}，写回模板
tmpl_src = BASE / "packs" / NAME / "files" / "src" / "{{cookiecutter.project_slug}}" / NAME
mapping = {}
for f in gen_src.glob("*.py"):
    mapping[f] = tmpl_src / f.name
mapping[gen_test] = BASE / "packs" / NAME / "files" / "tests" / f"test_{NAME}.py"

for gen, tgt in mapping.items():
    text = gen.read_text(encoding="utf-8")
    text = text.replace(f"from {PROBE}.", "from {{cookiecutter.project_slug}}.")
    text = text.replace(f"import {PROBE}.", "import {{cookiecutter.project_slug}}.")
    tgt.write_text(text, encoding="utf-8")
print("synced")
```

跑完后用 DeleteFile 工具删 `_fmt_probe`（PowerShell 的 Remove-Item 会被安全检查拦截）。

## 5. self_test 加场景

在 `self_test.py` 的 `SCENARIOS` 列表加一项（在通用工程包 eng 之前）：

```python
{"name": "<scenario>", "packs": "<name>", "extras": "", "desc": "..."},
```

然后跑 `python self_test.py`，必须全绿。多个 extra 写在同一方括号：`.[dev,api]`，不能 `.[dev],api`。

## 6. 框架自身门禁

```powershell
python -m ruff check .
python -m ruff format --check .
python -m mypy new_project.py self_test.py
```

临时探针目录（`_fmt_probe`、`_d` 等）必须先删掉，否则会被门禁扫到报错。

## 7. 回写 AI_INDEX

更新「当前状态」段：场景数、已完成能力包列表、待建列表。完成声明必须贴 self_test 的客观数据（测试数、覆盖率），禁止"应该没问题"式汇报。

## 避坑清单

- 删目录用 DeleteFile 工具，不用 `Remove-Item -Recurse -Force`（被安全检查拒）
- Shell 工具默认 cwd 是工作区根，不是 project-factory；调 `new_project.py` 用绝对路径或设 cwd 参数
- `pack.toml` 漏写会导致生成器报"未知能力包"但可用列表里却显示它（目录存在但缺清单）
- 含 `from <pkg>.errors import` 的文件同步后需替换回占位符；纯标准库的文件直接复制
