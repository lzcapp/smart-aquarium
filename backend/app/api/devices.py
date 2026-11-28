"""设备列表、控制、场景与耗电接口。"""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query

from app.middleware.errors import DataSourceError
from app.schemas.common import ok
from app.schemas.device import CommandPayload
from app.services.device_service import DeviceService

router = APIRouter()


@router.get("/devices", summary="设备列表", tags=["设备控制"])
def list_devices() -> dict:
    """返回当前生效源的设备。"""
    return ok(DeviceService().list_devices())


@router.get("/devices/{device_id}/energy", summary="设备耗电", tags=["设备控制"])
def device_energy(
    device_id: str,
    days: int = Query(default=7, ge=1, le=90),
) -> dict:
    """查询设备近 N 日耗电。"""
    return ok(DeviceService().energy(device_id, days))


@router.post("/devices/{device_id}/command", summary="设备开关", tags=["设备控制"])
def device_command(device_id: str, payload: CommandPayload) -> dict:
    """下发 ON/OFF 指令。"""
    result = DeviceService().control(device_id, payload.command)
    if not result["ok"] and not result["simulated"]:
        raise DataSourceError(result["message"] or "设备控制失败")
    return ok(result)


@router.post("/scenes/{scene_id}/run", summary="触发场景", tags=["设备控制"])
def run_scene(scene_id: str) -> dict:
    """执行米家场景。"""
    result = DeviceService().run_scene(scene_id)
    if not result["ok"] and not result["simulated"]:
        raise DataSourceError(result["message"] or "场景执行失败")
    return ok(result)

