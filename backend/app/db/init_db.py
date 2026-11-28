"""数据库初始化：备份 → 建表 → 列迁移 → 多账户引导 → 幂等 seed。

迁移失败时回滚并拒绝启动，绝不静默带病运行。
"""

from __future__ import annotations

import shutil
from datetime import datetime, timezone
from pathlib import Path

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.config import get_settings
from app.db.base import SessionLocal, create_tables, engine
from app.middleware.auth import hash_password
from app.repositories.metric_definition_repo import MetricDefinitionRepo
from app.repositories.setting_repo import SettingRepo
from app.repositories.user_repo import UserRepo
from app.services.binding_seed import seed_default_bindings
from app.services.event_migration_service import EventMigrationService
from app.services.metric_definition_service import MetricDefinitionService
from app.services.seed_service import seed_database
from app.services.switch_seed import seed_switch_categories
from app.services.tank_service import TankService


def _ensure_columns(table: str, columns: dict[str, str]) -> None:
    """为已存在的表补充新列（SQLite create_all 不修改既有表）。"""
    with engine.begin() as conn:
        existing = {str(row[1]) for row in conn.execute(text(f"PRAGMA table_info({table})"))}
        if not existing:
            return
        for name, ddl in columns.items():
            if name not in existing:
                conn.execute(text(f"ALTER TABLE {table} ADD COLUMN {name} {ddl}"))


def _normalize_reading_source_device() -> None:
    """把 readings.source_device_id 的 NULL 归一为空串，让唯一约束在 SQLite 真正生效。

    SQLite 中 NULL != NULL，(owner_id,metric,ts,source,source_device_id) 含可空列时
    唯一约束失效；归一为空串后约束才成立。

    关键：修复前 create_manual 允许同 (owner,metric,ts,source) 的 NULL 行重复存在，
    直接 UPDATE 会撞 uq_reading 导致 IntegrityError → 拒绝启动。因此先「去重」
    （仅针对 device 为 NULL 的重复组，保留最小 id），再 UPDATE；并只在存在 NULL 行时执行，
    避免每次启动全表重写。整个过程异常降级为告警，绝不因归一失败拒绝启动。
    """
    try:
        with engine.begin() as conn:
            existing = {str(row[1]) for row in conn.execute(text("PRAGMA table_info(readings)"))}
            if "source_device_id" not in existing:
                return
            null_count = int(
                conn.execute(
                    text("SELECT COUNT(*) FROM readings WHERE source_device_id IS NULL")
                ).scalar()
                or 0
            )
            if null_count == 0:
                return
            # 归一化前按 COALESCE(device,'') 全键去重（保留 MIN(id)）。用 COALESCE 而非仅
            # 「device IS NULL」，可同时覆盖 NULL 与 '' 并存导致 UPDATE 后撞唯一约束的情况。
            conn.execute(
                text(
                    "DELETE FROM readings WHERE id NOT IN ("
                    "  SELECT MIN(id) FROM readings"
                    "  GROUP BY owner_id, metric, ts, source, COALESCE(source_device_id, '')"
                    ")"
                )
            )
            conn.execute(
                text("UPDATE readings SET source_device_id='' WHERE source_device_id IS NULL")
            )
    except Exception as exc:  # noqa: BLE001 - 归一失败降级为告警，不阻断启动
        import logging

        logging.getLogger(__name__).warning(
            "readings.source_device_id 归一失败，已跳过（不影响启动，待人工处理）：%s", exc
        )


def _backup_database(tag: str = "multiuser") -> Path | None:
    """迁移前备份数据库，返回备份路径。"""
    path = get_settings().resolved_db_path
    if not path.exists():
        return None
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    backup = path.parent / f"backup_pre_{tag}_{stamp}.db"
    shutil.copy2(path, backup)
    return backup


def _ensure_bootstrap_user(db: Session) -> int:
    """确保存在承接 owner_id=1 数据的 bootstrap 账户，返回其 id。"""
    repo = UserRepo(db)
    users = repo.list_all()
    if users:
        for user in users:
            if user.is_bootstrap:
                return int(user.id)
        return int(users[0].id)

    settings = get_settings()
    email = settings.bootstrap_admin_email.strip().lower() or "admin@local"
    provided = settings.bootstrap_admin_password.strip()
    import secrets

    password = provided or secrets.token_urlsafe(12)
    user = repo.create(
        email=email,
        display_name="本机管理员",
        password_hash=hash_password(password),
        is_bootstrap=True,
        must_change_password=not bool(provided),
    )
    if not provided:
        print(f"[首次启动] 默认账户 {email}，初始密码：{password}（仅显示一次，请登录后修改）")
    return int(user.id)


def _seed_for_owner(db: Session, owner_id: int) -> None:
    """对单个账户执行幂等种子（鱼只/维护/趋势/定义/分类/绑定/默认缸）。"""
    seed_database(db, owner_id=owner_id)
    MetricDefinitionService(db, owner_id=owner_id).seed()
    seed_switch_categories(db, owner_id=owner_id)
    seed_default_bindings(db, owner_id=owner_id)
    TankService(db, owner_id=owner_id).ensure_default()


def seed_for_owner(db: Session, owner_id: int) -> None:
    """公开入口：新注册账户写入幂等预置数据（供注册流程复用）。"""
    _seed_for_owner(db, owner_id)


def init_db() -> None:
    """迁移、建表、引导账户并写入幂等预置数据；失败回滚拒绝启动。"""
    # 1. 迁移前备份
    _backup_database()
    # 2. 建表（新表自动创建）
    create_tables()
    # 3. 旧表列迁移
    _ensure_columns("readings", {"property_key": "VARCHAR(64)", "binding_id": "INTEGER"})
    _ensure_columns("maintenance_logs", {"event_type": "VARCHAR(32)", "metadata_json": "TEXT"})
    _ensure_columns("creatures", {"tank_id": "INTEGER"})
    # 3b. 归一 readings.source_device_id NULL → '' 以激活唯一约束
    _normalize_reading_source_device()

    db: Session = SessionLocal()
    try:
        # 4. 引导 bootstrap 账户（承接 owner_id=1 历史数据，无需 UPDATE）
        owner_id = _ensure_bootstrap_user(db)
        # 5. 幂等 seed（按账户隔离；含默认缸）
        _seed_for_owner(db, owner_id)
        # 5b. 为既有账户补种一次（修复历史版本注册未 seed 的账户；各步骤均幂等）
        for user in UserRepo(db).list_all():
            if int(user.id) != owner_id:
                _seed_for_owner(db, int(user.id))
        db.commit()
    except Exception as exc:  # noqa: BLE001
        db.rollback()
        raise RuntimeError(f"数据库迁移失败，已回滚并拒绝启动：{exc}") from exc
    finally:
        db.close()

    # 6. 旧 metadata_json → 类型化事件迁移（幂等；失败不阻断启动）
    try:
        db2: Session = SessionLocal()
        try:
            EventMigrationService(db2).run()
        finally:
            db2.close()
    except Exception:  # noqa: BLE001 - 迁移失败不阻断启动，日志留痕
        import logging

        logging.getLogger(__name__).warning("旧事件迁移失败，已跳过（不影响启动）", exc_info=True)


if __name__ == "__main__":  # pragma: no cover - 手动初始化入口
    init_db()
    print("数据库初始化完成")
