"""鱼缸 DTO。"""

from __future__ import annotations

from datetime import date

from pydantic import Field, field_validator, model_validator

from app.schemas.common import CamelModel


class TankDTO(CamelModel):
    """鱼缸响应。"""

    id: int
    name: str
    total_volume_l: float
    setup_on: str | None = None
    target_temp_min: float = 23.0
    target_temp_max: float = 24.0
    target_ph_min: float = 6.0
    target_ph_max: float = 6.8
    target_tds_min: float = 20.0
    target_tds_max: float = 60.0
    is_default: bool = False
    created_at: str | None = None
    updated_at: str | None = None


class TankCreate(CamelModel):
    """新增鱼缸请求。"""

    name: str = Field(min_length=1, max_length=80)
    total_volume_l: float = Field(gt=0, le=5000)
    setup_on: str | None = None
    target_temp_min: float = 23.0
    target_temp_max: float = 24.0
    target_ph_min: float = 6.0
    target_ph_max: float = 6.8
    target_tds_min: float = 20.0
    target_tds_max: float = 60.0
    is_default: bool = False

    @field_validator("setup_on")
    @classmethod
    def _validate_setup_on(cls, value: str | None) -> str | None:
        if value is not None:
            date.fromisoformat(value)
        return value

    @model_validator(mode="after")
    def _validate_bands(self) -> "TankCreate":
        """校验各目标带上限大于下限。"""
        for low, high, label in (
            (self.target_temp_min, self.target_temp_max, "温度"),
            (self.target_ph_min, self.target_ph_max, "pH"),
            (self.target_tds_min, self.target_tds_max, "TDS"),
        ):
            if low >= high:
                raise ValueError(f"{label}目标带下限必须小于上限")
        return self


class TankUpdate(CamelModel):
    """编辑鱼缸请求（部分字段）。"""

    name: str | None = Field(default=None, min_length=1, max_length=80)
    total_volume_l: float | None = Field(default=None, gt=0, le=5000)
    setup_on: str | None = None
    target_temp_min: float | None = None
    target_temp_max: float | None = None
    target_ph_min: float | None = None
    target_ph_max: float | None = None
    target_tds_min: float | None = None
    target_tds_max: float | None = None
    is_default: bool | None = None
