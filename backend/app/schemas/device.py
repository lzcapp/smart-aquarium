"""设备与控制 DTO。"""

from __future__ import annotations

from pydantic import Field

from app.models.enums import DeviceCommand, DeviceType, SourceKind
from app.schemas.common import CamelModel


class DeviceDTO(CamelModel):
    """设备视图。"""

    id: str
    name: str
    type: DeviceType
    online: bool
    properties: dict[str, object] = Field(default_factory=dict)
    source: SourceKind
    enabled: bool = True
    capabilities: list[str] = Field(default_factory=list)


class DeviceListDTO(CamelModel):
    """设备列表响应。"""

    items: list[DeviceDTO] = Field(default_factory=list)
    source: SourceKind = SourceKind.SIMULATION


class CommandPayload(CamelModel):
    """设备控制请求。"""

    command: DeviceCommand


class CommandResultDTO(CamelModel):
    """控制执行结果。"""

    ok: bool
    device_id: str
    command: str
    message: str
    executed_at: str
    simulated: bool = False


class EnergyPointDTO(CamelModel):
    """单日耗电点。"""

    date: str
    kwh: float


class EnergyResponseDTO(CamelModel):
    """耗电查询响应。"""

    points: list[EnergyPointDTO] = Field(default_factory=list)
