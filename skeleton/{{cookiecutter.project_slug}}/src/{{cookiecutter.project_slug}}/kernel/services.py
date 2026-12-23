"""内核服务名常量：集中管理，消灭魔法字符串。

能力包从这里 import 常量，不硬编码服务名字符串。

本阶段不入 contracts/ 冻结（服务名仍在演变，过早固化会僵化）；
待插件体系稳定、服务名收敛后，再评估是否固化为 contracts/services.md（清单，非 schema）。
"""

from __future__ import annotations

# 闭环三包（learning / evaluation / context）用到的服务
SKILLS_DIR = "skills_dir"  # learning / evaluation 共享的技能目录路径（由 context 包注册）
SKILLS_REGISTRY = "skills_registry"  # context 包注册的技能注册表
EXECUTOR = "executor"  # 评测执行器
ACTOR = "actor"  # 当前执行者标识
