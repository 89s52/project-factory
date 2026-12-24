"""错误码契约测试：枚举注册表唯一 + retryable 语义 + 向后兼容。"""

from __future__ import annotations

import pytest

from {{cookiecutter.project_slug}}.errors import (
    RETRYABLE_DEFAULT,
    AppError,
    ConfigError,
    ContractError,
    ErrorCode,
    NotFoundError,
    ValidationError,
)

# ── 1. 枚举注册表：成员值唯一、可迭代 ──


def test_error_code_members_unique() -> None:
    values = [m.value for m in ErrorCode]
    assert len(values) == len(set(values)), "错误码值不得重复"


def test_error_code_is_str_subclass() -> None:
    # 继承 str：成员与字符串值相等，序列化与历史断言兼容
    assert ErrorCode.ERR_CONFIG_INVALID == "E001"
    assert str(ErrorCode.ERR_CONFIG_INVALID) == "E001"


# ── 2. retryable 默认语义 ──


def test_retryable_defaults_cover_all_codes() -> None:
    # 每个登记的错误码都必须标注可否重试，不得漏
    assert set(RETRYABLE_DEFAULT) == set(ErrorCode)


@pytest.mark.parametrize(
    ("code", "expected"),
    [
        (ErrorCode.ERR_CONFIG_INVALID, False),
        (ErrorCode.ERR_CONTRACT_VIOLATION, False),
        (ErrorCode.ERR_VALIDATION, False),
        (ErrorCode.ERR_NOT_FOUND, False),
        (ErrorCode.ERR_UNKNOWN, False),
        (ErrorCode.ERR_TRANSPORT, True),  # 传输失败：瞬时，可重试
    ],
)
def test_retryable_semantics(code: ErrorCode, expected: bool) -> None:
    assert RETRYABLE_DEFAULT[code] is expected


# ── 3. 子类映射到枚举成员 + 字符串兼容（不破坏现有 .code == "E001" 断言）──


def test_subclass_codes_map_to_enum() -> None:
    assert ConfigError("x").code == ErrorCode.ERR_CONFIG_INVALID
    assert ContractError("x").code == ErrorCode.ERR_CONTRACT_VIOLATION
    assert ValidationError("x").code == ErrorCode.ERR_VALIDATION
    assert NotFoundError("blob", "k").code == ErrorCode.ERR_NOT_FOUND


def test_subclass_code_equals_legacy_string() -> None:
    # 历史断言 .code == "E001" 必须继续成立
    assert ConfigError("x").code == "E001"
    assert ContractError("x").code == "E002"
    assert ValidationError("x").code == "E003"
    assert NotFoundError("blob", "k").code == "E004"


def test_subclass_is_app_error() -> None:
    with pytest.raises(AppError):
        raise ConfigError("bad")


# ── 4. AppError 构造：code 归一化 ──


def test_app_error_default_code_is_unknown() -> None:
    err = AppError("boom")
    assert err.code == ErrorCode.ERR_UNKNOWN
    assert err.retryable is False


def test_resolve_code_normalization() -> None:
    # _resolve_code 归一化：None / 枚举 / 字符串值 / 字符串名 / 未登记字符串
    from {{cookiecutter.project_slug}}.errors import _resolve_code

    assert _resolve_code(None) == ErrorCode.ERR_UNKNOWN
    assert _resolve_code(ErrorCode.ERR_TRANSPORT) == ErrorCode.ERR_TRANSPORT
    assert _resolve_code("E001") == ErrorCode.ERR_CONFIG_INVALID
    assert _resolve_code("ERR_CONFIG_INVALID") == ErrorCode.ERR_CONFIG_INVALID
    assert _resolve_code("E999_UNREGISTERED") == "E999_UNREGISTERED"


def test_app_error_accepts_enum_member() -> None:
    err = AppError("boom", code=ErrorCode.ERR_TRANSPORT)
    assert err.code == ErrorCode.ERR_TRANSPORT
    assert err.retryable is True


def test_app_error_accepts_string_value() -> None:
    # 按值传字符串 "E001" → 解析为枚举成员
    err = AppError("boom", code="E001")
    assert err.code == ErrorCode.ERR_CONFIG_INVALID
    assert err.retryable is False


def test_app_error_accepts_string_member_name() -> None:
    # 按成员名传字符串（transport 包现有用法）→ 解析为枚举成员
    err = AppError("send failed", code="ERR_TRANSPORT")
    assert err.code == ErrorCode.ERR_TRANSPORT
    assert err.retryable is True


def test_app_error_unregistered_string_kept_verbatim() -> None:
    # 未登记的私造字符串码：保留原值不偷偷改名，retryable 兜底 False（不无限重试）
    err = AppError("boom", code="E999_CUSTOM")
    assert err.code == "E999_CUSTOM"
    assert err.retryable is False


def test_app_error_retryable_override() -> None:
    # 显式覆盖 retryable，优先于默认表
    err = AppError("x", code=ErrorCode.ERR_VALIDATION, retryable=True)
    assert err.retryable is True
    err2 = AppError("x", code=ErrorCode.ERR_TRANSPORT, retryable=False)
    assert err2.retryable is False


# ── 5. 异常消息格式保持 "[code] message" ──


def test_error_message_format() -> None:
    assert str(ConfigError("bad cfg")) == "[E001] bad cfg"
    assert str(NotFoundError("blob", "k")) == "[E004] blob 'k' not found"
