"""设备元数据 ORM；仅存环境变量引用名，绝不存 IP / token。"""

from __future__ import annotations

from sqlalchemy import Boolean, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.utils.timeutil import iso_utc


class Device(Base):
    """设备元数据表。"""

    __tablename__ = "devices"
    __table_args__ = (
        UniqueConstraint("owner_id", "source_kind", "external_id", name="uq_device"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    owner_id: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    external_id: Mapped[str] = mapped_column(String(120), nullable=False)
    name: Mapped[str] = mapped_column(String(80), nullable=False)
    type: Mapped[str] = mapped_column(String(24), nullable=False)
    source_kind: Mapped[str] = mapped_column(String(16), nullable=False)
    config_ref: Mapped[str | None] = mapped_column(String(64), nullable=True)
    enabled: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    capabilities_json: Mapped[str | None] = mapped_column(Text, nullable=True)
    last_seen_at: Mapped[str | None] = mapped_column(String(32), nullable=True)
    created_at: Mapped[str] = mapped_column(String(32), nullable=False, default=iso_utc)
    updated_at: Mapped[str] = mapped_column(String(32), nullable=False, default=iso_utc, onupdate=iso_utc)

    def __repr__(self) -> str:  # pragma: no cover
        return f"<Device id={self.id} name={self.name!r} type={self.type}>"
