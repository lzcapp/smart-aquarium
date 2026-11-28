"""数据源降级、模式切换与可选依赖缺失测试。"""

from __future__ import annotations

from app.datasources.cloud import MijiaCloudSource, _AVAILABLE as CLOUD_AVAILABLE
from app.datasources.lan import MijiaMiIOSource, _AVAILABLE as LAN_AVAILABLE
from app.datasources.manager import DataSourceManager
from app.datasources.simulation import SimulationSource
from app.models.enums import MetricType, SourceKind, SourceMode
from app.utils.timeutil import UTC
from datetime import datetime, timedelta


def test_empty_credentials_fall_back_to_simulation(manager: DataSourceManager) -> None:
    """空凭证时 active() 必须是仿真源。"""
    active = manager.active()
    assert isinstance(active, SimulationSource)
    status = manager.status()
    assert status["isSimulation"] is True
    assert status["activeSource"] == SourceKind.SIMULATION.value
    assert status["mode"] == SourceMode.AUTO.value


def test_simulation_has_30_days_data(manager: DataSourceManager) -> None:
    """仿真源提供连续 30 天数据且质量标记为 SIMULATED。"""
    now = datetime.now(UTC)
    items = manager.read_metrics(MetricType.WATER_TEMP, now - timedelta(days=30), now)
    assert len(items) > 100
    assert all(item.quality.value == "SIMULATED" for item in items)
    temperatures = [item.value for item in items]
    assert min(temperatures) > 20 and max(temperatures) < 28


def test_optional_sources_do_not_crash_without_libraries() -> None:
    """可选依赖缺失时仍可导入，health() 返回 UNAVAILABLE 且原因脱敏。"""
    from app.config import get_settings

    settings = get_settings()
    cloud = MijiaCloudSource(settings)
    lan = MijiaMiIOSource(settings)
    if not CLOUD_AVAILABLE:
        assert cloud.health().detail.startswith("依赖未安装")
    if not LAN_AVAILABLE:
        assert lan.health().detail.startswith("依赖未安装")
    assert cloud.credential_configured() is False
    assert lan.credential_configured() is False
    assert "token" not in cloud.health().detail.lower()


def test_mode_switch_to_simulation_and_back(manager: DataSourceManager) -> None:
    """模式切换无需重启即可生效。"""
    status = manager.set_mode(SourceMode.SIMULATION)
    assert status["activeSource"] == "SIMULATION"
    assert status["isSimulation"] is True
    status = manager.set_mode(SourceMode.AUTO)
    assert status["mode"] == "AUTO"
    assert status["isSimulation"] is True


def test_device_command_is_simulated(manager: DataSourceManager) -> None:
    """仿真模式的控制指令 simulated=true。"""
    from app.models.enums import DeviceCommand

    result = manager.control_device("sim-filter", DeviceCommand.ON)
    assert result.ok is True
    assert result.simulated is True
    assert "未下发真实设备" in result.message
