"""生物档案 ORM（鱼 / 虾 / 螺 / 水草统一建模）。"""

from __future__ import annotations

from sqlalchemy import CheckConstraint, Index, Integer, Numeric, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.utils.timeutil import iso_utc


class Creature(Base):
    """生物档案表。"""

    __tablename__ = "creatures"
    __table_args__ = (
        CheckConstraint("count >= 0", name="ck_creatures_count"),
        Index("idx_creatures_owner_status", "owner_id", "status"),
        Index("idx_creatures_owner_category", "owner_id", "category"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    owner_id: Mapped[int] = mapped_column(Integer, nullable=False, default=1, index=True)
    tank_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    name: Mapped[str] = mapped_column(String(80), nullable=False)
    category: Mapped[str] = mapped_column(String(16), nullable=False, default="FISH")
    count: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    added_on: Mapped[str] = mapped_column(String(10), nullable=False)
    status: Mapped[str] = mapped_column(String(16), nullable=False, default="ACTIVE")
    note: Mapped[str | None] = mapped_column(Text, nullable=True)
    unit_price: Mapped[float | None] = mapped_column(Numeric(10, 2), nullable=True)
    created_at: Mapped[str] = mapped_column(String(32), nullable=False, default=iso_utc)
    updated_at: Mapped[str] = mapped_column(String(32), nullable=False, default=iso_utc, onupdate=iso_utc)

    def __repr__(self) -> str:  # pragma: no cover - 调试辅助
        return f"<Creature id={self.id} name={self.name!r} category={self.category}>"
