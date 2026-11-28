"""水质 / 温度 / 功率记录 ORM。"""

from __future__ import annotations

from sqlalchemy import Float, Index, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.utils.timeutil import iso_utc


class Reading(Base):
    """指标记录表：REAL / SIMULATED / MANUAL 数据共存。"""

    __tablename__ = "readings"
    __table_args__ = (
        UniqueConstraint(
            "owner_id",
            "metric",
            "ts",
            "source",
            "source_device_id",
            name="uq_reading",
        ),
        Index("idx_readings_metric_ts", "owner_id", "metric", "ts"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    owner_id: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    metric: Mapped[str] = mapped_column(String(48), nullable=False)
    value: Mapped[float] = mapped_column(Float, nullable=False)
    property_key: Mapped[str | None] = mapped_column(String(64), nullable=True)
    binding_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    unit: Mapped[str] = mapped_column(String(16), nullable=False, default="")
    source: Mapped[str] = mapped_column(String(16), nullable=False)
    source_device_id: Mapped[str | None] = mapped_column(String(80), nullable=True)
    quality: Mapped[str] = mapped_column(String(16), nullable=False)
    ts: Mapped[str] = mapped_column(String(32), nullable=False)
    note: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[str] = mapped_column(String(32), nullable=False, default=iso_utc)

    def __repr__(self) -> str:  # pragma: no cover
        return f"<Reading id={self.id} metric={self.metric} value={self.value} ts={self.ts}>"
