"""语义指标绑定 ORM：把设备属性映射到鱼缸内 / 室内 / 室外等指标。"""

from __future__ import annotations

from sqlalchemy import Boolean, Float, Index, Integer, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.utils.timeutil import iso_utc


class MetricBinding(Base):
    """指标绑定表；source_device_id 为软引用，不设外键。"""

    __tablename__ = "metric_bindings"
    __table_args__ = (
        UniqueConstraint(
            "owner_id",
            "semantic_key",
            "source_kind",
            "source_device_id",
            "property_key",
            name="uq_metric_binding",
        ),
        Index("idx_binding_lookup", "owner_id", "semantic_key", "enabled", "priority", "id"),
        Index("idx_binding_source", "owner_id", "source_kind", "source_device_id"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    owner_id: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    semantic_key: Mapped[str] = mapped_column(String(48), nullable=False)
    source_kind: Mapped[str] = mapped_column(String(16), nullable=False)
    source_device_id: Mapped[str | None] = mapped_column(String(120), nullable=True)
    property_key: Mapped[str] = mapped_column(String(64), nullable=False)
    label: Mapped[str | None] = mapped_column(String(80), nullable=True)
    unit: Mapped[str] = mapped_column(String(16), nullable=False, default="")
    scale_factor: Mapped[float] = mapped_column(Float, nullable=False, default=1.0)
    offset: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    enabled: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    priority: Mapped[int] = mapped_column(Integer, nullable=False, default=100)
    is_primary: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    created_at: Mapped[str] = mapped_column(String(32), nullable=False, default=iso_utc)
    updated_at: Mapped[str] = mapped_column(String(32), nullable=False, default=iso_utc, onupdate=iso_utc)

    def __repr__(self) -> str:  # pragma: no cover
        return f"<MetricBinding id={self.id} {self.semantic_key} <- {self.source_kind}.{self.property_key}>"
