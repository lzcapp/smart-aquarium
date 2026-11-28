"""统一时间线 DTO。"""

from __future__ import annotations

from typing import Any

from pydantic import Field

from app.schemas.common import CamelModel


class TimelineItemDTO(CamelModel):
    """统一时间线条目（各域归并后）。"""

    id: str
    type: str
    type_label: str
    occurred_at: str
    title: str
    summary: str = ""
    details: dict[str, Any] = Field(default_factory=dict)
    source_quality: str | None = None
    legacy: bool = False


class TimelineResponse(CamelModel):
    """时间线响应。"""

    items: list[TimelineItemDTO] = Field(default_factory=list)
    next_cursor: str | None = None


__all__: list[str] = ["TimelineItemDTO", "TimelineResponse"]
