"""异常检测 DTO。"""

from __future__ import annotations

from pydantic import Field

from app.schemas.common import CamelModel


class AnomalyDTO(CamelModel):
    """异常检测结果。"""

    code: str
    name: str
    kind: str = "ANOMALY"
    level: str
    metric: str
    value: float | None = None
    delta: float | None = None
    detected_at: str
    message: str


class AnomalyListDTO(CamelModel):
    """异常列表响应。"""

    items: list[AnomalyDTO] = Field(default_factory=list)


class AnomalyRecomputeDTO(CamelModel):
    """强制重算响应。"""

    items: list[AnomalyDTO] = Field(default_factory=list)
    evaluated_at: str
