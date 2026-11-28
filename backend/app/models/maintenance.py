"""维护任务与打卡日志 ORM。"""

from __future__ import annotations

from sqlalchemy import CheckConstraint, ForeignKey, Index, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.utils.timeutil import iso_utc


class MaintenanceTask(Base):
    """维护任务表。"""

    __tablename__ = "maintenance_tasks"
    __table_args__ = (
        CheckConstraint("interval_days >= 0", name="ck_maint_interval"),
        Index("idx_maint_owner_due", "owner_id", "next_due_on"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    owner_id: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    title: Mapped[str] = mapped_column(String(120), nullable=False)
    type: Mapped[str] = mapped_column(String(32), nullable=False)
    last_done_on: Mapped[str | None] = mapped_column(String(10), nullable=True)
    interval_days: Mapped[int] = mapped_column(Integer, nullable=False)
    next_due_on: Mapped[str] = mapped_column(String(10), nullable=False)
    status: Mapped[str] = mapped_column(String(16), nullable=False, default="PENDING")
    note: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[str] = mapped_column(String(32), nullable=False, default=iso_utc)
    updated_at: Mapped[str] = mapped_column(String(32), nullable=False, default=iso_utc, onupdate=iso_utc)

    logs: Mapped[list[MaintenanceLog]] = relationship(
        "MaintenanceLog", back_populates="task", cascade="all, delete-orphan", passive_deletes=True
    )

    def __repr__(self) -> str:  # pragma: no cover
        return f"<MaintenanceTask id={self.id} title={self.title!r} due={self.next_due_on}>"


class MaintenanceLog(Base):
    """打卡日志表：每次打卡生成一条不可变留痕。"""

    __tablename__ = "maintenance_logs"
    __table_args__ = (
        Index("idx_maint_logs_task", "task_id", "done_on"),
        Index("idx_maint_logs_owner_done", "owner_id", "done_on"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    owner_id: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    task_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("maintenance_tasks.id", ondelete="CASCADE"),
        nullable=False,
    )
    done_on: Mapped[str] = mapped_column(String(10), nullable=False)
    done_at: Mapped[str] = mapped_column(String(32), nullable=False, default=iso_utc)
    previous_due_on: Mapped[str | None] = mapped_column(String(10), nullable=True)
    next_due_on: Mapped[str] = mapped_column(String(10), nullable=False)
    event_type: Mapped[str | None] = mapped_column(String(32), nullable=True)
    metadata_json: Mapped[str | None] = mapped_column(Text, nullable=True)
    note: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[str] = mapped_column(String(32), nullable=False, default=iso_utc)

    task: Mapped[MaintenanceTask] = relationship("MaintenanceTask", back_populates="logs")

    def __repr__(self) -> str:  # pragma: no cover
        return f"<MaintenanceLog id={self.id} task_id={self.task_id} done_on={self.done_on}>"
