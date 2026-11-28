"""鱼缸聚合根 ORM（Tank）。"""

from __future__ import annotations

from sqlalchemy import Boolean, CheckConstraint, Float, Integer, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.utils.timeutil import iso_utc


class Tank(Base):
    """鱼缸：容积、建缸日与目标水质带；每 owner 仅一个默认缸。"""

    __tablename__ = "tanks"
    __table_args__ = (
        CheckConstraint("total_volume_l > 0", name="ck_tank_volume"),
        UniqueConstraint("owner_id", "name", name="uq_tank_owner_name"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    owner_id: Mapped[int] = mapped_column(Integer, nullable=False, default=1, index=True)
    name: Mapped[str] = mapped_column(String(80), nullable=False)
    total_volume_l: Mapped[float] = mapped_column(Float, nullable=False, default=60.0)
    setup_on: Mapped[str | None] = mapped_column(String(10), nullable=True)
    target_temp_min: Mapped[float] = mapped_column(Float, nullable=False, default=23.0)
    target_temp_max: Mapped[float] = mapped_column(Float, nullable=False, default=24.0)
    target_ph_min: Mapped[float] = mapped_column(Float, nullable=False, default=6.0)
    target_ph_max: Mapped[float] = mapped_column(Float, nullable=False, default=6.8)
    target_tds_min: Mapped[float] = mapped_column(Float, nullable=False, default=20.0)
    target_tds_max: Mapped[float] = mapped_column(Float, nullable=False, default=60.0)
    is_default: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    created_at: Mapped[str] = mapped_column(String(32), nullable=False, default=iso_utc)
    updated_at: Mapped[str] = mapped_column(String(32), nullable=False, default=iso_utc, onupdate=iso_utc)

    def __repr__(self) -> str:  # pragma: no cover
        return f"<Tank id={self.id} name={self.name!r} volume={self.total_volume_l}L>"
