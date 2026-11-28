"""账户凭证 DTO：只接收字段、只回显键名，绝不回显明文。"""

from __future__ import annotations

from pydantic import Field, field_validator

from app.models.enums import SourceKind
from app.schemas.common import CamelModel


class CredentialSavePayload(CamelModel):
    """保存凭证请求（云端四件套或局域网设备 JSON）。"""

    kind: SourceKind
    fields: dict[str, str] = Field(default_factory=dict)

    @field_validator("fields")
    @classmethod
    def _strip(cls, value: dict[str, str]) -> dict[str, str]:
        return {str(key): str(item).strip() for key, item in value.items() if item is not None}


class CredentialSaveResultDTO(CamelModel):
    """保存凭证结果：仅键名与提示。"""

    saved_keys: list[str] = Field(default_factory=list)
    message: str = ""
