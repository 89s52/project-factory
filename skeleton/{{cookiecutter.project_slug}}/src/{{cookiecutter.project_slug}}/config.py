"""三层配置：环境变量 > .env > 默认值。"""

from __future__ import annotations

import os
from dataclasses import dataclass


@dataclass(frozen=True)
class Settings:
    debug: bool = False

    @classmethod
    def from_env(cls) -> Settings:
        env_name = "{{cookiecutter.project_slug_upper}}_DEBUG"
        enabled = os.getenv(env_name, "").lower() in {"1", "true", "yes"}
        return cls(debug=enabled)


settings = Settings.from_env()
