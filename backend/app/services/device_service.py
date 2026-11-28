"""设备聚合、控制下发、场景触发与耗电查询。"""

from __future__ import annotations

from typing import Any

from app.datasources.base import CommandResult
from app.datasources.manager import DataSourceManager, get_manager
from app.middleware.errors import NotFoundError
from app.models.enums import DeviceCommand, SourceKind


class DeviceService:
    """设备服务。"""

    def __init__(self, manager: DataSourceManager | None = None) -> None:
        self.manager = manager or get_manager()

    def list_devices(self) -> dict[str, Any]:
        """返回当前生效源的设备列表。"""
        devices = self.manager.read_devices()
        # 手动模式等设备不可读时会回退仿真设备，source 应反映实际返回的设备来源
        source = devices[0].source.value if devices else self.manager.active().kind.value
        return {
            "items": [device.to_dict() for device in devices],
            "source": source,
        }

    def control(self, device_id: str, command: DeviceCommand) -> dict[str, Any]:
        """下发控制命令。"""
        return _result_dict(self.manager.control_device(device_id, command))

    def run_scene(self, scene_id: str) -> dict[str, Any]:
        """触发场景。"""
        return _result_dict(self.manager.run_scene(scene_id))

    def energy(self, device_id: str, days: int = 7) -> dict[str, Any]:
        """查询近 N 日耗电；未知设备返回 404。"""
        devices = self.manager.read_devices()
        if not any(device.id == device_id for device in devices):
            raise NotFoundError("设备不存在")
        points = self.manager.get_statistics(device_id, days)
        return {"points": [point.to_dict() for point in points]}

    @staticmethod
    def active_source() -> SourceKind:
        """当前生效源类型。"""
        return get_manager().active().kind


def _result_dict(result: CommandResult) -> dict[str, Any]:
    """控制结果转 API 字典。"""
    return result.to_dict()


__all__ = ["DeviceService", "SourceKind"]
