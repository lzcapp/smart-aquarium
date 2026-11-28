"""数据源状态与配置 DTO（绝不回显凭证明文）。"""

from __future__ import annotations

from pydantic import Field

from app.models.enums import SourceHealth, SourceKind, SourceMode
from app.schemas.common import CamelModel


class SourceDescriptorDTO(CamelModel):
    """数据源描述；只包含 configured 布尔与脱敏 detail。"""

    kind: SourceKind
    name: str
    configured: bool
    health: SourceHealth
    detail: str = ""
    capabilities: dict[str, bool] = Field(default_factory=dict)


class SourceStatusDTO(CamelModel):
    """全局数据源状态。"""

    mode: SourceMode
    active_source: SourceKind
    source_health: SourceHealth
    is_simulation: bool
    degraded_reason: str | None = None
    sources: list[SourceDescriptorDTO] = Field(default_factory=list)
    updated_at: str = ""


class SourceListDTO(CamelModel):
    """数据源列表响应。"""

    sources: list[SourceDescriptorDTO] = Field(default_factory=list)


class TestPayload(CamelModel):
    """测试连接请求。"""

    kind: SourceKind


class TestResultDTO(CamelModel):
    """测试连接结果（detail 已脱敏）。"""

    ok: bool
    detail: str = ""
    latency_ms: int = 0
    checked_at: str = ""


class ModePayload(CamelModel):
    """模式切换请求。"""

    mode: SourceMode


class CredentialPayload(CamelModel):
    """凭证保存请求；字段均为可选，空串表示清空。"""

    kind: SourceKind
    fields: dict[str, str] = Field(default_factory=dict)


class CredentialSaveDTO(CamelModel):
    """凭证保存响应：只返回写入的键名，不返回值。"""

    saved_keys: list[str] = Field(default_factory=list)
    message: str = "ok"
