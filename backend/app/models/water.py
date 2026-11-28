"""换水/加水事件 ORM（WaterChangeEvent）。"""

from __future__ import annotations

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Float,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.utils.timeutil import iso_utc


class WaterChangeEvent(Base):
    """类型化换水事件：升数/水源/温度/除氯/添加剂/水质快照。"""

    __tablename__ = "water_change_events"
    __table_args__ = (
        CheckConstraint("volume_l > 0 AND volume_l <= 2000", name="ck_water_volume"),
        CheckConstraint("water_temp_c IS NULL OR (water_temp_c >= 0 AND water_temp_c <= 45)", name="ck_water_temp"),
        CheckConstraint("ph_before IS NULL OR (ph_before >= 0 AND ph_before <= 14)", name="ck_water_ph_before"),
        CheckConstraint("ph_after IS NULL OR (ph_after >= 0 AND ph_after <= 14)", name="ck_water_ph_after"),
        CheckConstraint("tds_before IS NULL OR tds_before >= 0", name="ck_water_tds_before"),
        CheckConstraint("tds_after IS NULL OR tds_after >= 0", name="ck_water_tds_after"),
        UniqueConstraint("owner_id", "client_request_id", name="uq_water_client"),
        Index("idx_water_owner_at", "owner_id", "event_at"),
        Index("idx_water_owner_type", "owner_id", "water_type"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    owner_id: Mapped[int] = mapped_column(Integer, nullable=False, default=1, index=True)
    tank_id: Mapped[int] = mapped_column(Integer, nullable=False)
    event_type: Mapped[str] = mapped_column(String(16), nullable=False, default="CHANGE")
    volume_l: Mapped[float] = mapped_column(Float, nullable=False)
    water_type: Mapped[str] = mapped_column(String(16), nullable=False, default="TAP")
    water_temp_c: Mapped[float | None] = mapped_column(Float, nullable=True)
    dechlorinated: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    dechlorinator_product: Mapped[str | None] = mapped_column(String(80), nullable=True)
    additives_json: Mapped[str | None] = mapped_column(Text, nullable=True)
    ph_before: Mapped[float | None] = mapped_column(Float, nullable=True)
    ph_after: Mapped[float | None] = mapped_column(Float, nullable=True)
    tds_before: Mapped[float | None] = mapped_column(Float, nullable=True)
    tds_after: Mapped[float | None] = mapped_column(Float, nullable=True)
    event_at: Mapped[str] = mapped_column(String(32), nullable=False)
    note: Mapped[str | None] = mapped_column(Text, nullable=True)
    client_request_id: Mapped[str] = mapped_column(String(64), nullable=False)
    maintenance_log_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    created_at: Mapped[str] = mapped_column(String(32), nullable=False, default=iso_utc)

    def __repr__(self) -> str:  # pragma: no cover
        return f"<WaterChangeEvent id={self.id} {self.event_type} {self.volume_l}L {self.water_type}>"
