"""键值配置 ORM（告警规则 / 场景 ID / 目标水温带）。"""

from __future__ import annotations

from sqlalchemy import Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.utils.timeutil import iso_utc


class AppSetting(Base):
    """应用设置表。"""

    __tablename__ = "app_settings"
    __table_args__ = (UniqueConstraint("owner_id", "key", name="uq_setting"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    owner_id: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    key: Mapped[str] = mapped_column(String(80), nullable=False)
    value_json: Mapped[str] = mapped_column(Text, nullable=False)
    updated_at: Mapped[str] = mapped_column(String(32), nullable=False, default=iso_utc, onupdate=iso_utc)

    def __repr__(self) -> str:  # pragma: no cover
        return f"<AppSetting id={self.id} key={self.key!r}>"
