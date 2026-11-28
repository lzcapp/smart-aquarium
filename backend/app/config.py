"""全局配置与 .env 读写。

凭证只保存在项目根目录的 .env 中；本模块提供受限的键更新与 0600 权限写入，
任何接口都不得回显明文凭证。
"""

from __future__ import annotations

import os
import stat
from pathlib import Path
from typing import Any

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

# 目录层级：backend/app/config.py -> app(0) -> backend(1) -> 项目根(2)
PROJECT_ROOT: Path = Path(__file__).resolve().parents[2]
BACKEND_ROOT: Path = PROJECT_ROOT / "backend"
ENV_FILE: Path = PROJECT_ROOT / ".env"

# 允许通过凭证接口写入的环境变量键（白名单，禁止任意键写入）
CREDENTIAL_KEYS: frozenset[str] = frozenset(
    {
        "MIJIA_USER_ID",
        "MIJIA_SSECURITY",
        "MIJIA_DEVICE_ID",
        "MIJIA_SERVICE_TOKEN",
        "MIIO_DEVICES_JSON",
    }
)


class Settings(BaseSettings):
    """从环境变量 / .env 读取的运行配置。"""

    model_config = SettingsConfigDict(
        env_file=str(ENV_FILE),
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # 数据源
    data_source_mode: str = Field(default="auto", description="auto/cloud/lan/manual/simulation")
    sim_seed: int = Field(default=42)

    # 数据库
    db_path: str = Field(default="./data/smart_aquarium.db")

    # 探活与降级
    probe_interval_sec: int = Field(default=10)
    degrade_after_failures: int = Field(default=2)

    # 服务
    api_host: str = Field(default="127.0.0.1")
    api_port: int = Field(default=8000)
    log_level: str = Field(default="INFO")
    allowed_origins: str = Field(
        default="http://localhost,http://127.0.0.1",
        description="逗号分隔的 CORS 允许来源；生产环境填写真实域名",
    )
    public_base_url: str = Field(default="", description="对外公开基址，便于反代与文档展示")

    # 目标水温带
    target_temp_min: float = Field(default=23.0)
    target_temp_max: float = Field(default=24.0)

    # 默认缸容积（升），用于新账户默认 Tank
    default_tank_volume_l: float = Field(default=60.0)

    # 认证与多账户（安全配置：缺失时首次启动自动生成强随机值写入 .env，绝不为空运行）
    jwt_secret: str = Field(default="")
    credential_master_key: str = Field(default="")
    allow_registration: bool = Field(default=True)
    bootstrap_admin_email: str = Field(default="admin@local")
    bootstrap_admin_password: str = Field(default="")

    # 凭证（旧版 .env 键，仅迁移用途；新版凭证存每账户加密表）
    mijia_user_id: str = Field(default="")
    mijia_ssecurity: str = Field(default="")
    mijia_device_id: str = Field(default="")
    mijia_service_token: str = Field(default="")
    miio_devices_json: str = Field(default="")

    @property
    def resolved_db_path(self) -> Path:
        """把相对路径解析为基于项目根目录的绝对路径。"""
        path = Path(self.db_path)
        if not path.is_absolute():
            path = PROJECT_ROOT / path
        return path

    @property
    def cloud_credential_keys(self) -> dict[str, str]:
        """米家云端凭证映射。"""
        return {
            "MIJIA_USER_ID": self.mijia_user_id,
            "MIJIA_SSECURITY": self.mijia_ssecurity,
            "MIJIA_DEVICE_ID": self.mijia_device_id,
            "MIJIA_SERVICE_TOKEN": self.mijia_service_token,
        }

    @property
    def lan_credentials_configured(self) -> bool:
        """局域网是否配置了至少一个设备。"""
        raw = self.miio_devices_json.strip()
        if not raw or raw in ("[]", "null"):
            return False
        try:
            import json

            return bool(json.loads(raw))
        except (ValueError, TypeError):
            return False


_settings_cache: Settings | None = None


def get_settings(force_reload: bool = False) -> Settings:
    """获取全局配置；force_reload 用于凭证热更新。"""
    global _settings_cache
    if _settings_cache is None or force_reload:
        if force_reload:
            # pydantic-settings 会读取进程环境，需先同步 .env 中的最新值
            _load_env_into_process()
        _settings_cache = Settings()
    return _settings_cache


# 凭证键名 -> Settings 字段名，用于把账户级凭证覆盖到适配器配置
CREDENTIAL_FIELD_MAP: dict[str, str] = {
    "MIJIA_USER_ID": "mijia_user_id",
    "MIJIA_SSECURITY": "mijia_ssecurity",
    "MIJIA_DEVICE_ID": "mijia_device_id",
    "MIJIA_SERVICE_TOKEN": "mijia_service_token",
    "MIIO_DEVICES_JSON": "miio_devices_json",
}


def settings_with_credentials(base: Settings, credentials: dict[str, str]) -> Settings:
    """返回把账户级凭证覆盖到凭证字段后的 Settings 副本（不修改原对象）。"""
    updates: dict[str, str] = {}
    for key, value in credentials.items():
        field = CREDENTIAL_FIELD_MAP.get(str(key).upper())
        if field is not None:
            updates[field] = "" if value is None else str(value)
    if not updates:
        return base
    return base.model_copy(update=updates)


def _load_env_into_process() -> None:
    """把 .env 内容同步到 os.environ，供 pydantic-settings 与适配器读取。"""
    # 测试环境由 conftest 注入临时 DB_PATH，禁止被项目 .env 覆盖
    if os.environ.get("SMART_AQUARIUM_TESTING") == "1":
        return
    if not ENV_FILE.exists():
        return
    try:
        from dotenv import dotenv_values
    except ImportError:  # pragma: no cover - python-dotenv 为必装依赖
        dotenv_values = None  # type: ignore[assignment]

    if dotenv_values is not None:
        for key, value in dotenv_values(str(ENV_FILE)).items():
            if value is not None:
                os.environ[key] = value
        return

    # 兜底：手工解析 KEY=VALUE
    for line in ENV_FILE.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        os.environ[key.strip()] = value.strip()


def ensure_security_keys() -> dict[str, str]:
    """确保 JWT_SECRET / CREDENTIAL_MASTER_KEY 存在且非空。

    安全配置不可降级为空：若 .env 缺失这些键，首次启动自动生成强随机值写入 .env（0600），
    并从控制台给出一次中文提示。这样既满足「空 .env 一键启动」又绝不空密钥运行。
    返回键名 -> 状态（"existing" / "generated"）。
    """
    import secrets

    statuses: dict[str, str] = {}
    generated: dict[str, str] = {}
    for key, length in (("JWT_SECRET", 48), ("CREDENTIAL_MASTER_KEY", 32)):
        current = os.environ.get(key, "").strip()
        if current:
            statuses[key] = "existing"
            continue
        generated[key] = secrets.token_urlsafe(length)
        statuses[key] = "generated"

    if generated:
        # 用受限写入，仅追加缺失键
        _append_env_keys(generated)
        for key, value in generated.items():
            os.environ[key] = value
        print("[安全初始化] 已自动生成并写入 .env：" + "、".join(generated.keys()))
    return statuses


def _append_env_keys(values: dict[str, str]) -> None:
    """把缺失的安全键追加到 .env，收紧权限为 0600。"""
    lines: list[str] = []
    if ENV_FILE.exists():
        lines = ENV_FILE.read_text(encoding="utf-8").splitlines()
    present = {
        line.split("=", 1)[0].strip()
        for line in lines
        if line.strip() and not line.startswith("#") and "=" in line
    }
    for key, value in values.items():
        if key not in present:
            lines.append(f"{key}={value}")
    ENV_FILE.write_text("\n".join(lines) + "\n", encoding="utf-8")
    try:
        ENV_FILE.chmod(stat.S_IRUSR | stat.S_IWUSR)
    except OSError:
        pass


def write_credentials(fields: dict[str, Any]) -> list[str]:
    """把凭证写入项目根 .env，仅更新白名单键，返回已保存的键名（非明文）。

    文件权限收紧为 0600；不记录日志、不返回凭证值。
    """
    updates: dict[str, str] = {}
    for key, value in fields.items():
        if key not in CREDENTIAL_KEYS or value is None:
            continue
        text = str(value).strip()
        # 空字符串表示清空该凭证
        updates[key] = text

    if not updates:
        return []

    existed = ENV_FILE.exists()
    lines: list[str] = []
    if existed:
        lines = ENV_FILE.read_text(encoding="utf-8").splitlines()

    seen: set[str] = set()
    result: list[str] = []
    for index, line in enumerate(lines):
        stripped = line.strip()
        if not stripped or stripped.startswith("#") or "=" not in stripped:
            continue
        key = stripped.split("=", 1)[0].strip()
        if key in updates:
            lines[index] = f"{key}={updates[key]}"
            seen.add(key)
            result.append(key)

    for key, value in updates.items():
        if key not in seen:
            if lines and lines[-1].strip():
                lines.append("")
            lines.append(f"{key}={value}")
            result.append(key)

    ENV_FILE.write_text("\n".join(lines) + "\n", encoding="utf-8")
    try:
        ENV_FILE.chmod(stat.S_IRUSR | stat.S_IWUSR)  # 0600
    except OSError:
        # Windows 上 chmod 受限，忽略；文档已说明需手动收紧权限
        pass

    # 同步进程环境并刷新配置缓存
    for key, value in updates.items():
        os.environ[key] = value
    get_settings(force_reload=True)
    return sorted(result)
