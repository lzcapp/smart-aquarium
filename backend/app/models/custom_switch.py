"""用户自定义开关 ORM：SWITCH/LEVEL/GAUGE 三种控制能力。"""

from __future__ import annotations

from sqlalchemy import Boolean, Index, Integer, Float, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.utils.timeutil import iso_utc


class CustomSwitch(Base):
    """用户自定义语义开关；软引用设备，不设外键。"""

    __tablename__ = "custom_switches"
    __table_args__ = (
        UniqueConstraint("owner_id", "name", name="uq_custom_switch_name"),
        Index("idx_switch_order", "owner_id", "enabled", "sort_order", "id"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    owner_id: Mapped[int] = mapped_column(Integer, nullable=False, default=1, index=True)
    name: Mapped[str] = mapped_column(String(80), nullable=False)
    icon_key: Mapped[str] = mapped_column(String(32), nullable=False, default="power")
    category: Mapped[str] = mapped_column(String(32), nullable=False, default="OTHER")
    control_kind: Mapped[str] = mapped_column(String(16), nullable=False, default="SWITCH")
    options_json: Mapped[str | None] = mapped_column(Text, nullable=True)
    value_unit: Mapped[str | None] = mapped_column(String(16), nullable=True)
    gauge_metric_key: Mapped[str | None] = mapped_column(String(48), nullable=True)
    current_value: Mapped[str | None] = mapped_column(String(48), nullable=True)
    source_kind: Mapped[str] = mapped_column(String(16), nullable=False, default="SIMULATION")
    external_id: Mapped[str | None] = mapped_column(String(120), nullable=True)
    config_ref: Mapped[str | None] = mapped_column(String(64), nullable=True)
    command_map_json: Mapped[str | None] = mapped_column(Text, nullable=True)
    state_property: Mapped[str] = mapped_column(String(64), nullable=False, default="state")
    power_property: Mapped[str] = mapped_column(String(64), nullable=False, default="powerW")
    freshness_threshold_sec: Mapped[int] = mapped_column(Integer, nullable=False, default=900)
    typical_power_w: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    enabled: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    sort_order: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    note: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[str] = mapped_column(String(32), nullable=False, default=iso_utc)
    updated_at: Mapped[str] = mapped_column(String(32), nullable=False, default=iso_utc, onupdate=iso_utc)
