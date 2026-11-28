"""健康分 DTO。"""

from __future__ import annotations

from pydantic import Field

from app.schemas.common import CamelModel


class ScoreComponentDTO(CamelModel):
    """单项评分明细。"""

    code: str
    label: str
    score: float
    weight: int
    max_score: int
    reason: str
    metric_key: str | None = None


class HealthScoreDTO(CamelModel):
    """养缸健康分响应。"""

    score: float
    grade: str
    components: list[ScoreComponentDTO] = Field(default_factory=list)
    evaluated_at: str
    source: str  # REAL | PARTIAL | NO_DATA
