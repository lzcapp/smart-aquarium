"""统一 API 信封与 camelCase 基类。"""

from __future__ import annotations

from typing import Any, Generic, TypeVar

from pydantic import BaseModel, ConfigDict
from pydantic.alias_generators import to_camel

T = TypeVar("T")


class CamelModel(BaseModel):
    """所有 DTO 的基类：Python 用 snake_case，JSON 用 camelCase。"""

    model_config = ConfigDict(
        alias_generator=to_camel,
        populate_by_name=True,
        from_attributes=True,
    )


class APIResponse(CamelModel, Generic[T]):
    """统一响应信封 {code, data, message}。"""

    code: int = 0
    data: T | None = None
    message: str = "ok"


def ok(data: Any, message: str = "ok") -> dict[str, Any]:
    """构造成功信封字典（由 FastAPI 按别名序列化）。"""
    return {"code": 0, "data": data, "message": message}


def storage_dict(model: BaseModel) -> dict[str, Any]:
    """把 DTO 转为 ORM 可用的 snake_case 字典（枚举转值、忽略未设置字段）。"""
    from enum import Enum

    result: dict[str, Any] = {}
    for key, value in model.model_dump(exclude_unset=True, by_alias=False).items():
        if isinstance(value, Enum):
            result[key] = value.value
        elif isinstance(value, BaseModel):
            result[key] = value.model_dump(mode="json", by_alias=False)
        else:
            result[key] = value
    return result
