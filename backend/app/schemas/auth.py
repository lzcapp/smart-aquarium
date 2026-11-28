"""认证相关 DTO：注册、登录、改密与用户信息。"""

from __future__ import annotations

from pydantic import Field, field_validator

from app.schemas.common import CamelModel


def _validate_email(value: str) -> str:
    """轻量邮箱校验：本地部署允许 admin@local 这类内网域名。"""
    normalized = value.strip().lower()
    if "@" not in normalized or normalized.startswith("@") or normalized.endswith("@"):
        raise ValueError("邮箱格式不正确")
    if len(normalized) > 120 or " " in normalized:
        raise ValueError("邮箱格式不正确")
    return normalized


class RegisterPayload(CamelModel):
    """注册请求。"""

    email: str
    password: str = Field(min_length=8, max_length=128)
    display_name: str = Field(min_length=1, max_length=80)

    @field_validator("email")
    @classmethod
    def _email(cls, value: str) -> str:
        return _validate_email(value)

    @field_validator("display_name")
    @classmethod
    def _name(cls, value: str) -> str:
        return value.strip()

    @field_validator("password")
    @classmethod
    def _password(cls, value: str) -> str:
        """至少 8 位且含字母与数字。"""
        if len(value) < 8 or not any(c.isalpha() for c in value) or not any(c.isdigit() for c in value):
            raise ValueError("密码需至少 8 位且包含字母与数字")
        return value


class LoginPayload(CamelModel):
    """登录请求。"""

    email: str
    password: str = Field(min_length=1, max_length=128)

    @field_validator("email")
    @classmethod
    def _email(cls, value: str) -> str:
        return _validate_email(value)


class ChangePasswordPayload(CamelModel):
    """修改密码请求。"""

    old_password: str = Field(min_length=1, max_length=128)
    new_password: str = Field(min_length=8, max_length=128)

    @field_validator("new_password")
    @classmethod
    def _password(cls, value: str) -> str:
        if len(value) < 8 or not any(c.isalpha() for c in value) or not any(c.isdigit() for c in value):
            raise ValueError("新密码需至少 8 位且包含字母与数字")
        return value


class UserDTO(CamelModel):
    """用户信息（绝不含 password_hash）。"""

    id: int
    email: str
    display_name: str
    is_bootstrap: bool = False
    must_change_password: bool = False
    created_at: str = ""


class AuthResultDTO(CamelModel):
    """登录/注册成功结果。"""

    user: UserDTO
    access_token: str
    must_change_password: bool = False


class AccessTokenDTO(CamelModel):
    """刷新令牌结果。"""

    access_token: str
