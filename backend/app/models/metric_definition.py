"""配置驱动的语义指标定义表：运行时以数据库为准，支持用户自定义 key。"""

from __future__ import annotations

from sqlalchemy import Boolean, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.utils.timeutil import iso_utc


class MetricDefinition(Base):
    """指标定义；is_system=1 的种子定义禁止删除但可改显示名/阈值。"""

    __tablename__ = "metric_definitions"
    __table_args__ = (UniqueConstraint("owner_id", "key", name="uq_metric_definition_key"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    owner_id: Mapped[int] = mapped_column(Integer, nullable=False, default=1, index=True)
    key: Mapped[str] = mapped_column(String(48), nullable=False)
    label: Mapped[str] = mapped_column(String(80), nullable=False)
    unit: Mapped[str] = mapped_column(String(16), nullable=False, default="")
    group_key: Mapped[str] = mapped_column(String(32), nullable=False)
    value_type: Mapped[str] = mapped_column(String(16), nullable=False, default="NUMBER")
    display_rule: Mapped[str] = mapped_column(String(16), nullable=False, default="plain")
    color_token: Mapped[str] = mapped_column(String(32), nullable=False, default="--text")
    target_band_json: Mapped[str | None] = mapped_column(Text, nullable=True)
    reference_band_json: Mapped[str | None] = mapped_column(Text, nullable=True)
    thresholds_json: Mapped[str | None] = mapped_column(Text, nullable=True)
    freshness_threshold_sec: Mapped[int] = mapped_column(Integer, nullable=False, default=900)
    source_hint: Mapped[str] = mapped_column(String(24), nullable=False, default="DEVICE")
    aliases_json: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    deprecated: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    canonical_key: Mapped[str | None] = mapped_column(String(48), nullable=True)
    is_system: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    enabled: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    sort_order: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    created_at: Mapped[str] = mapped_column(String(32), nullable=False, default=iso_utc)
    updated_at: Mapped[str] = mapped_column(String(32), nullable=False, default=iso_utc, onupdate=iso_utc)
