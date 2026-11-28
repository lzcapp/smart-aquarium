"""生物生命周期事件 ORM（加鱼/减鱼/死亡/转移/生病/康复）。"""

from __future__ import annotations

from sqlalchemy import (
    CheckConstraint,
    Float,
    Index,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.utils.timeutil import iso_utc


class LivestockEvent(Base):
    """类型化生物事件：每类字段有约束，替代无 schema 的 metadata_json。"""

    __tablename__ = "livestock_events"
    __table_args__ = (
        CheckConstraint("count > 0", name="ck_livestock_count"),
        CheckConstraint("size_cm IS NULL OR size_cm > 0", name="ck_livestock_size"),
        CheckConstraint("unit_price IS NULL OR unit_price >= 0", name="ck_livestock_price"),
        UniqueConstraint("owner_id", "client_request_id", name="uq_livestock_client"),
        Index("idx_livestock_owner_date", "owner_id", "event_date"),
        Index("idx_livestock_owner_species", "owner_id", "species_name"),
        Index("idx_livestock_owner_type", "owner_id", "event_type"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    owner_id: Mapped[int] = mapped_column(Integer, nullable=False, default=1, index=True)
    tank_id: Mapped[int] = mapped_column(Integer, nullable=False)
    creature_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    event_type: Mapped[str] = mapped_column(String(16), nullable=False)
    species_name: Mapped[str] = mapped_column(String(80), nullable=False)
    category: Mapped[str] = mapped_column(String(16), nullable=False, default="FISH")
    count: Mapped[int] = mapped_column(Integer, nullable=False)
    size_cm: Mapped[float | None] = mapped_column(Float, nullable=True)
    unit_price: Mapped[float | None] = mapped_column(Numeric(10, 2), nullable=True)
    event_date: Mapped[str] = mapped_column(String(10), nullable=False)
    event_at: Mapped[str] = mapped_column(String(32), nullable=False)
    reason: Mapped[str | None] = mapped_column(String(80), nullable=True)
    note: Mapped[str | None] = mapped_column(Text, nullable=True)
    client_request_id: Mapped[str] = mapped_column(String(64), nullable=False)
    maintenance_log_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    created_at: Mapped[str] = mapped_column(String(32), nullable=False, default=iso_utc)

    def __repr__(self) -> str:  # pragma: no cover
        return f"<LivestockEvent id={self.id} {self.event_type} {self.species_name} x{self.count}>"
