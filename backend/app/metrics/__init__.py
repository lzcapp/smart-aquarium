"""语义指标注册表包：后端唯一指标定义源（DB 驱动 + 代码种子兜底）。"""

from app.metrics.registry import (
    DEFAULT_GROUPS,
    DEFAULT_METRICS,
    METRIC_DICT_VERSION,
    REGISTRY,
    MetricDefinition,
    MetricRegistry,
    dictionary,
    expand_metric,
    is_known_metric,
)

__all__ = [
    "DEFAULT_GROUPS",
    "DEFAULT_METRICS",
    "METRIC_DICT_VERSION",
    "REGISTRY",
    "MetricDefinition",
    "MetricRegistry",
    "dictionary",
    "expand_metric",
    "is_known_metric",
]
