"""配置驱动的指标分组表：前端 Tab 由本表动态生成。"""

from __future__ import annotations

from sqlalchemy import Boolean, Integer, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.utils.timeutil import iso_utc


class MetricGroup(Base):
    """指标分组；is_system=1 禁止删除但可改显示名。"""

    __tablename__ = "metric_groups"
    __table_args__ = (UniqueConstraint("owner_id", "key", name="uq_metric_group_key"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    owner_id: Mapped[int] = mapped_column(Integer, nullable=False, default=1, index=True)
    key: Mapped[str] = mapped_column(String(32), nullable=False)
    label: Mapped[str] = mapped_column(String(80), nullable=False)
    sort_order: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    enabled: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    is_system: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    created_at: Mapped[str] = mapped_column(String(32), nullable=False, default=iso_utc)
    updated_at: Mapped[str] = mapped_column(String(32), nullable=False, default=iso_utc, onupdate=iso_utc)
