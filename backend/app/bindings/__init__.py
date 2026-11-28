"""共享绑定基础设施：指标绑定与自定义开关共用的值对象、解析器与发现接口。"""

from app.bindings.target import BindingTarget
from app.bindings.resolver import BindingResolver, ResolutionResult

__all__ = ["BindingResolver", "BindingTarget", "ResolutionResult"]
