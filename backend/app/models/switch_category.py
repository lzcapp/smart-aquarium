"""配置驱动的设备分类目录表：前端表单分类 Chip 由本表生成。"""

from __future__ import annotations

from sqlalchemy import Boolean, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.utils.timeutil import iso_utc


class SwitchCategory(Base):
    """开关分类；is_system=1 不可删除，但可被用户修改（不覆盖）。"""

    __tablename__ = "switch_categories"
    __table_args__ = (UniqueConstraint("owner_id", "key", name="uq_switch_category_key"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    owner_id: Mapped[int] = mapped_column(Integer, nullable=False, default=1, index=True)
    key: Mapped[str] = mapped_column(String(32), nullable=False)
    label: Mapped[str] = mapped_column(String(80), nullable=False)
    icon_keys_json: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    default_control_kind: Mapped[str] = mapped_column(String(16), nullable=False, default="SWITCH")
    sort_order: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    enabled: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    is_system: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    created_at: Mapped[str] = mapped_column(String(32), nullable=False, default=iso_utc)
    updated_at: Mapped[str] = mapped_column(String(32), nullable=False, default=iso_utc, onupdate=iso_utc)
