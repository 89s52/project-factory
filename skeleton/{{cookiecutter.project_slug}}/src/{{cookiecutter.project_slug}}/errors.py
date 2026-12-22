"""统一错误码与异常。禁止在业务代码里散落硬编码错误信息。"""

from __future__ import annotations


class AppError(Exception):
    """所有业务异常的基类，带错误码。"""

    code: str = "E000"

    def __init__(self, message: str, code: str | None = None) -> None:
        if code is not None:
            self.code = code
        self.message = message
        super().__init__(f"[{self.code}] {message}")


class ConfigError(AppError):
    """配置缺失或非法。"""

    code = "E001"


class ContractError(AppError):
    """契约校验失败（数据违反 contracts/ 下的冻结 schema）。"""

    code = "E002"


class ValidationError(AppError):
    """输入数据不合法。"""

    code = "E003"


class NotFoundError(AppError):
    """资源不存在。"""

    code = "E004"

    def __init__(self, resource_type: str, resource_id: str) -> None:
        super().__init__(f"{resource_type} '{resource_id}' not found")
