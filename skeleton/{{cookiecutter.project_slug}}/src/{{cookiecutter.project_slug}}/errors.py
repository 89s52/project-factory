"""统一错误码与异常。禁止在业务代码里散落硬编码错误信息。

所有业务异常必须携带登记过的错误码（``ErrorCode`` 枚举，唯一注册表），
禁止私造字符串错误码。``retryable`` 标记是 outbox / queue 重试决策的依据。

``ErrorCode`` 继承 ``str``：成员与字符串值相等
（``ErrorCode.ERR_CONFIG_INVALID == "E001"``），序列化与历史字符串比较、
``.code == "E001"`` 断言保持兼容——升级不破坏现有调用。
"""

from __future__ import annotations

from enum import Enum


class ErrorCode(str, Enum):
    """错误码唯一注册表（基础设施级）。

    新增错误码必须先在此登记一行，禁止在业务代码里私造字符串错误码。
    项目专属业务码可在本项目子类/契约中扩展，但基础设施级码登记于此。
    """

    ERR_UNKNOWN = "E000"
    ERR_CONFIG_INVALID = "E001"
    ERR_CONTRACT_VIOLATION = "E002"
    ERR_VALIDATION = "E003"
    ERR_NOT_FOUND = "E004"
    ERR_TRANSPORT = "E005"

    def __str__(self) -> str:
        # str(member) 返回短码值（如 "E001"），与历史字符串 code 的行为一致；
        # 成员本身仍 == 其值（ErrorCode.ERR_CONFIG_INVALID == "E001"），json 序列化也输出值。
        return str(self.value)


# 每个错误码默认是否可重试——outbox 派发器 / queue worker 重试与否的判据。
# 可重试 = 瞬时故障，重试可能成功（超时、传输失败）；
# 不可重试 = 确定性失败，重试无意义（配置错、校验错、契约违反、未找到）。
RETRYABLE_DEFAULT: dict[ErrorCode, bool] = {
    ErrorCode.ERR_UNKNOWN: False,
    ErrorCode.ERR_CONFIG_INVALID: False,
    ErrorCode.ERR_CONTRACT_VIOLATION: False,
    ErrorCode.ERR_VALIDATION: False,
    ErrorCode.ERR_NOT_FOUND: False,
    ErrorCode.ERR_TRANSPORT: True,
}

# 成员名 → 成员 的反查表（兼容按名传字符串，如 code="ERR_TRANSPORT"）
_NAME_INDEX: dict[str, ErrorCode] = {m.name: m for m in ErrorCode}


def _resolve_code(code: str | ErrorCode | None) -> ErrorCode | str:
    """把传入的 code 归一化。

    - ``None`` → ``ERR_UNKNOWN``
    - 已是 ``ErrorCode`` 成员 → 原样返回
    - 字符串：先按值匹配（``"E001"``），再按成员名匹配（``"ERR_CONFIG_INVALID"``）；
      都不命中 → 保留原字符串（未登记的私造码，retryable 兜底 False，不偷偷改名）
    """
    if code is None:
        return ErrorCode.ERR_UNKNOWN
    if isinstance(code, ErrorCode):
        return code
    try:
        return ErrorCode(code)
    except ValueError:
        pass
    return _NAME_INDEX.get(code, code)


class AppError(Exception):
    """所有业务异常的基类，带错误码与可重试标记。"""

    code: ErrorCode | str = ErrorCode.ERR_UNKNOWN

    def __init__(
        self,
        message: str,
        code: str | ErrorCode | None = None,
        *,
        retryable: bool | None = None,
    ) -> None:
        resolved: ErrorCode | str = self.code if code is None else _resolve_code(code)
        self.code = resolved
        self.message = message
        if retryable is not None:
            self.retryable = retryable
        elif isinstance(resolved, ErrorCode):
            self.retryable = RETRYABLE_DEFAULT.get(resolved, False)
        else:
            # 未登记的字符串码：默认不可重试，避免无限重试
            self.retryable = False
        super().__init__(f"[{resolved}] {message}")


class ConfigError(AppError):
    """配置缺失或非法。"""

    code = ErrorCode.ERR_CONFIG_INVALID


class ContractError(AppError):
    """契约校验失败（数据违反 contracts/ 下的冻结 schema）。"""

    code = ErrorCode.ERR_CONTRACT_VIOLATION


class ValidationError(AppError):
    """输入数据不合法。"""

    code = ErrorCode.ERR_VALIDATION


class NotFoundError(AppError):
    """资源不存在。"""

    code = ErrorCode.ERR_NOT_FOUND

    def __init__(self, resource_type: str, resource_id: str) -> None:
        super().__init__(f"{resource_type} '{resource_id}' not found")
