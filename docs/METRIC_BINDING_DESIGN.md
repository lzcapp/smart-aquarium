# 指标绑定增量架构设计（METRIC BINDING DESIGN v1.2 · 最终修订）

> **v1.2 变更**：① `/api/metric-bindings/options` 无凭证时不得列仿真虚拟设备（只列真实已配置来源）；② 明确数据新鲜度方案与 REAL/SIMULATED/MANUAL/DERIVED 四类 ts 来源；③ DashboardSummary 增加 ageSeconds/stale；④ **账户隔离、owner_id=user_id、每账户加密凭证见 `docs/MULTIUSER_DESIGN.md`**。仪表盘**趋势图仿真历史数据按 team-lead 当前边界保留**，不在本次隐藏范围内。
> **关联**：氨氮/亚硝酸盐（NH3/NO2 种子）、养缸健康分、周报、异常检测、维护记录见 `docs/INSIGHT_FEATURES_DESIGN.md`；加鱼/换水等类型化领域事件与 Tank 聚合见 `docs/DOMAIN_MODEL_DESIGN.md`。

> **v1.1 更新（用户补充「数据源与设备类型」示例图）**：图仅为数据类型示例，**不是 UI 参考**，UI 继续沿用深色编辑风自研。本次补充：寿命型语义指标（FILTER_LIFE_PERCENT / FILTER_REMAINING_HOURS）、数据新鲜度（ageSeconds / stale）、**配置驱动的自定义指标与分组**（用户可新增 key 不改代码）。设备侧能力模型（switch / level / gauge）与 CommandResult 兼容方案见 `DEVICE_SWITCH_DESIGN.md` v1.1。

> 架构师：高见远（Gao）· 日期：增量需求
> 用户需求：「数据源可以选择，例如哪一项是鱼缸水温、哪一项是室内温度（湿度）、甚至哪一项是室外温度（湿度）等」
> 性质：对 `ARCHITECTURE.md` 与**正在实现中的代码**的最小增量变更；保留 SQLite、API 信封、camelCase、仿真不伪装真实、编辑风 UI、Docker/CI 约定；owner_id 与凭证归属已按 `MULTIUSER_DESIGN.md` 升级为账户级。
> **关联文档**：智能插座「自定义开关」增量见 `docs/DEVICE_SWITCH_DESIGN.md`。两份设计共享 `backend/app/bindings/`（`BindingTarget` / `BindingResolver` / `discovery`）与前端 `BindingOptionSelect.tsx`；本文 I01 中的 `BindingResolver` 应实现为该共享基类的指标专用子类，`simulation.py` 的新指标配置与新仿真设备由工程师合并为一次编辑。

---

## 0. 设计总览与取舍摘要

| 决策点 | 结论 | 理由 |
|---|---|---|
| 绑定关系存哪里 | **新建 `metric_bindings` 表** | 需要唯一约束、索引、启用开关、优先级、事务化“设为首选”；`app_settings.value_json` 是不透明 JSON，无法约束与查询，且修改需整块读写，易冲突 |
| 语义指标定义存哪里 | **v1.1 改为「代码种子 + `metric_definitions` 表 + API 下发 + 前端常量兜底」** | 用户明确「不限于这些」，需自定义新增 key/分组而不改代码；代码种子仅首次初始化，运行时以数据库为准；前端不得硬编码枚举，断网时用兜底常量 |
| readings 表如何承载语义 | **`readings.metric` 直接存语义 key**（扩宽为 48 字符），新增 `property_key`、`binding_id` 溯源字段 | 避免「metric + semantic_key」双真值；旧数据 key 全部保留为注册表中的合法 key 或别名，无需数据迁移 |
| 旧 key 兼容 | 注册表提供 `aliases`/`canonical_key`，查询时展开为 `IN (...)` | `AIR_TEMP` / `HUMIDITY` 旧数据自动归入室内组，旧 API 调用不改也能用 |
| 一个属性绑多个语义 | 允许，UI 给冲突提示 | 例如同一温湿度计可同时作为室内温度参考与室外参考（用户的临时场景） |
| 多来源绑同一语义 | 允许，**主绑定优先 → priority 升序 → id 升序**；趋势图按 (key,ts,source,device,property) 去重 | 支持「云端水温为主、手动补录兜底」「室内温度局域网优先、云端备用」 |
| 仿真降级 | 绑定链失败时逐个尝试候选，全失败才落仿真并标 `quality=SIMULATED` | 保留「仿真绝不伪装真实」红线；全局 `isSimulation` 不变，新增**按指标 quality**展示 |

### 0.1 无凭证行为契约（硬性）

1. `GET /api/metric-bindings/options` 无凭证时返回 `sources: []`，**不列仿真虚拟设备/属性**，绑定表单显示「请先配置数据源」引导。
2. 无凭证时**不允许创建以 SIMULATION 为来源的可绑定目标**；种子里的 SIMULATION 绑定仅供趋势图历史数据演示，不在选项/表单中出现。
3. 数据新鲜度由后端 `ageSeconds/stale` 提供，读不到显示 UNKNOWN，不猜值。
4. **趋势图仿真历史数据保留**（数据演示），不属于设备占位隐藏范围。

---

## 1. 数据模型增量

### 1.1 新表 `metric_bindings`（新增文件 `backend/app/models/metric_binding.py`）

| 字段 | 类型 | 约束 / 说明 |
|---|---|---|
| id | INTEGER | PK, AUTOINCREMENT |
| owner_id | INTEGER | NOT NULL，v1.2 起为登录用户 id（迁移期兼容旧值 1，见 `MULTIUSER_DESIGN.md`） |
| semantic_key | VARCHAR(48) | NOT NULL，语义指标 key（注册表校验） |
| source_kind | VARCHAR(16) | NOT NULL；CLOUD / LAN / MANUAL / SIMULATION |
| source_device_id | VARCHAR(120) | NULL；米家 did / LAN external_id / 仿真设备 id；MANUAL 可为 NULL |
| property_key | VARCHAR(64) | NOT NULL；设备原始属性名或仿真虚拟属性名（如 `temperature`、`temp`、`humidity`、`powerW`、`WATER_TEMP`） |
| label | VARCHAR(80) | NULL，用户自定义备注（如「阳台温湿度计」） |
| unit | VARCHAR(16) | NOT NULL DEFAULT ''，默认取注册表单位，可覆盖 |
| scale_factor | REAL | NOT NULL DEFAULT 1.0，`value * scale_factor + offset` |
| offset | REAL | NOT NULL DEFAULT 0.0，用于 °F→°C 等换算 |
| enabled | BOOLEAN | NOT NULL DEFAULT 1 |
| priority | INTEGER | NOT NULL DEFAULT 100，数字越小越优先 |
| is_primary | BOOLEAN | NOT NULL DEFAULT 0，同语义指标最多一个首选（服务层事务保证） |
| created_at / updated_at | TEXT(32) | NOT NULL，ISO8601 UTC |

**约束与索引**
- `UniqueConstraint("owner_id","semantic_key","source_kind","source_device_id","property_key", name="uq_metric_binding")` —— 防止重复绑定。SQLite 唯一索引对 NULL 不冲突，服务层再做一次显式查重。
- `Index("idx_binding_lookup","owner_id","semantic_key","enabled","priority","id")`
- `Index("idx_binding_source","owner_id","source_kind","source_device_id")`

**关系**：**不设外键**指向 `devices` —— 云端设备由 API 动态发现，未必在 `devices` 表中有行；`source_device_id` 为软引用。与 `readings` 通过 `readings.binding_id` 软关联（记录写入时的绑定快照，绑定删除后历史仍可读，故不设 FK ON DELETE）。

### 1.2 现有表增量 `readings`（修改 `backend/app/models/reading.py`）

| 变更 | 说明 |
|---|---|
| `metric: String(24)` → `String(48)` | SQLite 无实际长度限制，仅为 ORM 与 DTO 一致性；**无需数据迁移** |
| 新增 `property_key: String(64) NULL` | 记录原始属性名（溯源） |
| 新增 `binding_id: Integer NULL` | 记录绑定 ID（溯源，软引用） |

`UniqueConstraint uq_reading` **保持不变**（owner_id, metric, ts, source, source_device_id）。注意：同一 ts + source + device 若由两个 binding（不同 property）写同一语义 key，唯一键会冲突 → 读取链路按优先级去重，**只保留一条**（见 3.3），不重复入库。

### 1.3 明确取舍：为什么不用 `app_settings.value_json`

1. 绑定需要按 `semantic_key` 高频查询与排序，JSON 只能全量解析；
2. 需要唯一约束防止重复绑定、需要 `enabled`/`priority` 的索引化过滤；
3. 「设为首选」要求同语义指标内原子互斥，表事务天然支持，JSON 需读改写整块、并发易丢更新；
4. 后续多用户（P2）可仅按 `owner_id` 分区，JSON 方案要重构。

`app_settings` 仍保留其原用途（告警阈值、场景、seed 版本），只新增一个 `metric_binding_seed_version` 键用于幂等种子。

### 1.4 增量类图（Mermaid）

```mermaid
classDiagram
    direction TB
    class MetricDefinition {
        +str key
        +str label
        +str unit
        +str group
        +str color_token
        +dict target_band
        +dict reference_band
        +dict thresholds
        +bool deprecated
        +str canonical_key
        +List~str~ aliases
    }
    class MetricRegistry {
        +Dict~str,MetricDefinition~ definitions
        +get(key) MetricDefinition
        +all_keys() List~str~
        +expand(key) List~str~
        +canonical(key) str
        +dictionary() dict
        +validate(key) bool
    }
    class MetricBinding {
        +int id
        +int owner_id
        +str semantic_key
        +str source_kind
        +str source_device_id
        +str property_key
        +str label
        +str unit
        +float scale_factor
        +float offset
        +bool enabled
        +int priority
        +bool is_primary
    }
    class MetricBindingRepo {
        +list(semantic_key) List~MetricBinding~
        +candidates(semantic_key) List~MetricBinding~
        +set_primary(id) MetricBinding
        +reset_defaults() int
    }
    class MetricBindingService {
        +list() dict
        +create(data) MetricBinding
        +update(id, data) MetricBinding
        +delete(id) bool
        +set_primary(id) MetricBinding
        +options() dict
        +reset() dict
    }
    class BindingResolver {
        -MetricBindingRepo repo
        -float cache_ttl
        +resolve(semantic_key) List~MetricBinding~
        +invalidate() None
    }
    class DataSourceManager {
        +read_metrics(metric, since, until, device_id, property_key) List~Reading~
        +read_semantic_metric(key, since, until) List~Reading~
    }
    class Reading {
        +str metric
        +float value
        +str property_key
        +int binding_id
        +DataQuality quality
    }

    MetricRegistry o-- MetricDefinition
    MetricBindingService --> MetricBindingRepo
    MetricBindingRepo --> MetricBinding
    BindingResolver --> MetricBindingRepo
    BindingResolver --> MetricRegistry
    DataSourceManager --> BindingResolver
    DataSourceManager --> MetricRegistry
    DataSourceManager --> Reading
    MetricBinding ..> MetricRegistry : semantic_key 校验
```

---

## 2. 语义指标注册表

### 2.1 新增文件

- `backend/app/metrics/__init__.py`（包标识，导出 registry）
- `backend/app/metrics/registry.py`（唯一定义源）
- `frontend/src/types/metric.ts`（前端类型 + **兜底常量**，与后端字典同源但仅作离线降级）
- `frontend/src/store/useMetricStore.ts`（字典与绑定的运行时缓存）

### 2.2 规范指标清单

> `group` 决定前端分组 Tab；`target_band` 只用于有明确目标带的指标；`reference_band` 为柔和参考区间，不产生硬告警；颜色使用 design token 变量名，不写死色值。

| key | 中文显示名 | 单位 | 分组 | target/reference band | 告警阈值 | 颜色 token | 备注 |
|---|---|---|---|---|---|---|---|
| `WATER_TEMP` | 鱼缸水温 | °C | `TANK` / 鱼缸内 | target 23–24；reference 22–26 | <20 或 >30 DANGER | `--temp` | 主指标，唯一有目标带 |
| `PH` | 酸碱度 pH | '' | `TANK` / 鱼缸内 | reference 6.0–6.8 | 不硬告警 | `--ph` | 弱酸软水参考 |
| `TDS` | 总溶解固体 | ppm | `TANK` / 鱼缸内 | reference 20–60 | 不硬告警 | `--tds` | — |
| `INDOOR_TEMP` | 室内温度 | °C | `INDOOR` / 室内 | reference 18–28 | 不硬告警 | `--temp` | 原 `AIR_TEMP` 的正名 |
| `INDOOR_HUMIDITY` | 室内湿度 | % | `INDOOR` / 室内 | reference 40–70 | 不硬告警 | `--ph` | 原 `HUMIDITY` 的正名 |
| `OUTDOOR_TEMP` | 室外温度 | °C | `OUTDOOR` / 室外 | reference -10–40 | 不硬告警 | `--temp` | 新指标 |
| `OUTDOOR_HUMIDITY` | 室外湿度 | % | `OUTDOOR` / 室外 | reference 30–95 | 不硬告警 | `--ph` | 新指标 |
| `POWER_W` | 设备功率 | W | `DEVICE` / 设备 | — | <5W WARN（沿用设备规则） | `--accent` | 设备页使用 |
| `ENERGY_KWH` | 耗电量 | kWh | `DEVICE` / 设备 | — | — | `--accent` | 近 7 日柱状图 |
| `FILTER_LIFE_PERCENT` | 滤芯寿命 | % | `CONSUMABLE` / 耗材 | reference >20 | <20 WARN（可配） | `--warn` | 只读 gauge；可由维护周期推算或米家属性读取 |
| `FILTER_REMAINING_HOURS` | 滤芯剩余时间 | h | `CONSUMABLE` / 耗材 | — | <=24 WARN（可配） | `--warn` | 与上一项成对展示，来自同一来源 |
| `AIR_TEMP` | 环境温度（旧） | °C | `INDOOR` | — | — | `--temp` | `deprecated=true`, `canonical_key=INDOOR_TEMP` |
| `HUMIDITY` | 湿度（旧） | % | `INDOOR` | — | — | `--ph` | `deprecated=true`, `canonical_key=INDOOR_HUMIDITY` |

**别名展开规则**：`MetricRegistry.expand("INDOOR_TEMP") == ["INDOOR_TEMP","AIR_TEMP"]`；`expand("INDOOR_HUMIDITY") == ["INDOOR_HUMIDITY","HUMIDITY"]`；其余返回自身。查询与 latest 都用展开后的 key 列表。

**v1.1 新增定义字段**（每条指标定义都带，供前端通用渲染，避免分支硬编码）：
- `value_type`：`NUMBER` | `PERCENT` | `ENUM` | `GAUGE` —— 决定组件形态（数字卡 / 进度条 / 档位文本 / 只读量表）。
- `freshness_threshold_sec`：数据陈旧阈值（秒），默认温度/湿度 900（15 分钟）、寿命类 86400（24 小时）、手动录入按 `24*3600`；DTO 据此计算 `stale`。
- `display_rule`：`plain` | `progress` | `countdown`，寿命类用 `progress` + `countdown` 组合。
- `source_hint`：`DEVICE` | `MANUAL` | `MAINTENANCE_DERIVED` | `SIMULATION`，仅作 UI 引导，不强制。

### 2.3 前后端共享字典的落地

**v1.1 起注册表是「代码种子 + 数据库定义」双层结构**（满足用户「不限于这些、可自定义新增指标而不改代码」）：
- 代码中的 `DEFAULT_METRICS` 元组只作为**首次启动的种子**；
- 运行时以 `metric_definitions` 表为准，`MetricRegistry` 从库加载并缓存（TTL 60s，CRUD 后 `invalidate()`）；
- 前端字典完全由 `GET /api/metrics/dictionary` 驱动，`FALLBACK_METRIC_DICTIONARY` 只在接口失败时兜底。

```python
# backend/app/metrics/registry.py（v1.1 骨架）
class MetricRegistry:
    def get(self, key: str) -> MetricDefinition: ...     # 优先缓存， miss 查库
    def is_known(self, key: str) -> bool: ...            # 自定义 key 校验
    def expand(self, key: str) -> list[str]: ...         # 别名展开（别名也入库可配）
    def canonical(self, key: str) -> str: ...
    def dictionary(self) -> dict: ...                    # 按 group 组装下发
    def invalidate(self) -> None: ...                    # 定义 CRUD 后调用
```

```ts
// frontend/src/types/metric.ts（兜底常量，仅字典接口失败时使用）
export const FALLBACK_METRIC_DICTIONARY: MetricDefinition[] = [ /* 与初始种子一致 */ ];
```

- 后端 `GET /api/metrics/dictionary` 下发 `{version, groups:[{key,label,sortOrder,metrics:[MetricDefinitionDTO]}], aliases:{...}}`；`version` 取定义表最大 `updated_at`（ISO8601），不再写死常量。
- 前端 `useMetricStore` 拉字典覆盖兜底常量；失败时使用常量并提示「字典离线，使用内置定义」。
- **前端禁止写死 `MetricType` 联合类型做业务分支**：`MetricKey = string`；渲染形态由 `value_type`/`display_rule` 决定，颜色由 `color_token` 决定，分组由 `group` 决定。
- 字典缓存可存 localStorage（P1），key 含 version。

### 2.4 配置驱动的定义表（新增 `backend/app/models/metric_definition.py`）

**表 `metric_definitions`**

| 字段 | 类型 | 说明 |
|---|---|---|
| id / owner_id | INTEGER | PK / 默认 1 |
| key | VARCHAR(48) | NOT NULL UNIQUE(owner_id,key)；用户自定义 key 用 `CUSTOM_` 前缀提示，允许任意 `[A-Z0-9_]` |
| label | VARCHAR(80) | NOT NULL，中文显示名 |
| unit | VARCHAR(16) | 默认 '' |
| group_key | VARCHAR(32) | NOT NULL，关联 `metric_groups.key` |
| value_type | VARCHAR(16) | NUMBER/PERCENT/ENUM/GAUGE |
| display_rule | VARCHAR(16) | plain/progress/countdown |
| color_token | VARCHAR(32) | 默认 `--text` |
| target_band_json / reference_band_json / thresholds_json | TEXT | 可选 JSON |
| freshness_threshold_sec | INTEGER | 默认 900 |
| source_hint | VARCHAR(24) | DEVICE/MANUAL/MAINTENANCE_DERIVED/SIMULATION |
| aliases_json | TEXT | JSON 字符串数组，旧 key 归一用 |
| is_system | BOOLEAN | 系统种子定义，禁止删除但可改显示名/阈值 |
| enabled / sort_order | BOOLEAN / INTEGER | 控制展示与顺序 |
| created_at / updated_at | TEXT(32) | — |

**表 `metric_groups`**：`owner_id, key, label, sort_order, enabled, is_system`；唯一 `(owner_id,key)`。用户可新增「缸外设备」「阳台」等分组，前端 Tab 由字典动态生成，无硬编码。
**迁移**：两张表由 `create_all()` 新建；`metric_binding_seed` 同时把 2.2 表全部定义写入（幂等：`is_system=1` 的定义只在缺失时插入，用户改动不被覆盖）；新增独立 setting key `metric_definition_seed_version="1"`。

---

## 3. 读取链路改造

### 3.1 Protocol 最小扩展（修改 `backend/app/datasources/base.py`）

```python
def read_metrics(
    self,
    metric: MetricType,
    since: datetime,
    until: datetime,
    device_id: str | None = None,
    property_key: str | None = None,   # 新增：原始属性名；None 表示沿用旧硬编码映射
) -> list[Reading]: ...
```

`Reading` 数据类新增两个可选字段（`slots=True` 需同步修改 `to_dict()`）：

```python
property_key: str | None = None
binding_id: int | None = None
```

`metric` 字段保持 `MetricType | str`（现有枚举新增成员即可兼容，见 1.2 与 2.2）。

### 3.2 各适配器改造点（均为最小变更）

| 文件 | 改动 |
|---|---|
| `datasources/simulation.py` | `_METRIC_CONFIG` 增加 `HUMIDITY`(55,6,2)、`OUTDOOR_TEMP`(22,2.4,0.8)、`OUTDOOR_HUMIDITY`(58,8,2.5)；`SIM_METRICS` 加入这三项；`read_metrics` 支持 `property_key`（若 property_key 为已知语义 key 则直接生成该序列）；新增仿真设备 `sim-thermo`（温湿度计，`properties` 含 `temperature/humidity`） |
| `datasources/cloud.py` | `read_metrics` 中把请求的属性名从 `metric.value` 改为 `property_key or metric.value`；`_extract_value(props, metric)` 增加按 `property_key` 精确取值（支持嵌套 `{"value":...}`）；`read_devices().properties` 合并 `get_props(did, ["temperature","humidity","power"])` 结果，供绑定选项下拉使用（失败则保留 model，不影响设备列表） |
| `datasources/lan.py` | `read_metrics` 中 `_extract_status(props, metric)` 改为先按 `property_key` 精确取 `vars(status)` / dict 键，再回退旧候选键；`read_devices` 已返回状态属性，保持不变 |
| `datasources/manual.py` | 无需改签名语义：`property_key` 固定忽略；`read_metrics` 支持 query 的别名 key 展开由 `ReadingService` 处理 |
| `datasources/manager.py` | 保留原 `read_metrics`（供旧调用与设备功率使用）；**新增** `read_semantic_metric()`（见 3.3）；`read_metrics` 透传新增 `property_key` 参数 |

### 3.3 `DataSourceManager.read_semantic_metric()` 算法（核心）

```python
def read_semantic_metric(
    self, key: str, since: datetime, until: datetime
) -> list[Reading]:
    canonical = REGISTRY.canonical(key)          # 别名归一
    candidates = self._bindings.resolve(canonical)  # 已启用绑定，primary→priority→id
    results: list[Reading] = []

    if not candidates:
        # 未绑定回退：按旧链路读 canonical key（仿真默认绑好时通常不会走到这里）
        results.extend(self.read_metrics(MetricType(canonical), since, until))
    else:
        for binding in candidates:
            source = self.sources.get(binding.source_kind)
            if source is None:
                continue
            try:
                items = source.read_metrics(
                    metric=_native_metric_for(binding),  # 优先 property_key 映射，失败用 canonical
                    since=since,
                    until=until,
                    device_id=binding.source_device_id,
                    property_key=binding.property_key,
                )
            except Exception as exc:
                self._record_failure(source, safe_message(exc))
                continue                          # 尝试下一个候选绑定
            self._record_success(source)
            for item in items:
                value = float(item.value) * binding.scale_factor + binding.offset
                item.metric = canonical            # 统一语义 key
                item.value = round(value, 4)
                item.unit = binding.unit or item.unit or REGISTRY.get(canonical).unit
                item.property_key = binding.property_key
                item.binding_id = binding.id
                # quality 原样保留：REAL / SIMULATED / MANUAL，绝不升级
                results.append(item)
            if results:
                break                              # 主绑定成功即停止，避免重复值

    if not results:
        # 所有候选失败 → 仿真兜底，quality=SIMULATED，绝不伪称 REAL
        results.extend(
            self.sources[SourceKind.SIMULATION].read_metrics(
                MetricType(canonical), since, until
            )
        )

    return _dedupe_and_sort(results)               # 见下方去重规则
```

**去重规则 `_dedupe_and_sort`**：键为 `(metric, ts, source.value, source_device_id or "", property_key or "")`；同键保留 `priority` 最小者对应的记录（无绑定信息时保留先出现者）；按 `ts` 升序。

**冲突与优先级规则（写进 UI 提示文案）**
1. 同一语义指标：只有一个 `is_primary=true`；设置首选时服务层在同一事务内把该 key 其他绑定置 0。
2. 候选顺序：`is_primary DESC, priority ASC, id ASC`。
3. 一个绑定失败（超时/缺凭证/属性不存在）自动尝试下一候选；全部失败才落仿真。
4. 一个设备属性绑到多个语义指标：允许，但编辑页显示「该属性已绑定到 N 个指标」提醒；写入 `readings` 时各语义独立一行。
5. 读数不落库：`read_semantic_metric` 返回的是**实时视图**，`readings` 表仍只存 seed 的仿真基线与手动补录（保持现有行为，避免每 15s 轮询写爆 SQLite）。

### 3.4 服务层与告警改造

- `backend/app/services/reading_service.py`
  - `trend(metric=...)`：用 `REGISTRY.expand(metric)` 得到 keys，逐个调 `read_semantic_metric`；不传 metric 时默认取 `[WATER_TEMP, INDOOR_TEMP, INDOOR_HUMIDITY]`（由字典 `default_chart` 标记决定，兼容旧 `PH/TDS` 可同时包含）。返回增加 `definitions`（本次涉及的字典条目）与 `groups`，保留 `targetBand` 兼容字段。
  - `latest(metrics=...)`：改为动态 key 字典 `result[canonicalKey] = ReadingDTO`，同时保留 `waterTemp/ph/tds` 三个旧字段（兼容现有 `DashboardService` 与前端）。
  - `create_manual`：`metric` 用 `REGISTRY.canonical()` 归一后写入；`property_key="MANUAL_VALUE"`、`binding_id=None`。
  - **寿命类指标推导**（v1.1）：`FILTER_LIFE_PERCENT` / `FILTER_REMAINING_HOURS` 取值优先级 = ①米家/局域网属性绑定（如 `filter_life`、`filterLifeLevel`）→ ②手动录入 → ③维护周期推导。推导公式：`remainingHours = (next_due_on 当日 23:59 Asia/Shanghai − now) / 3600`；`lifePercent = clamp(remainingHours / (interval_days*24) * 100, 0, 100)`。结果 `quality=DERIVED`（新增枚举成员，前端文案「推算」），`source=MANUAL`，`property_key="MAINTENANCE_DERIVED"`，`note="由维护周期推算"`；无到期日返回 null，绝不伪造 0%。
  - **数据新鲜度（明确方案）**：**后端 DTO 补 `ageSeconds` 与 `stale`**，前端不自行用本地时钟计算（避免客户端时钟漂移造成误判）；`ts` 仍为 ISO8601 UTC，前端仅按 Asia/Shanghai/本地时区格式化为「N 分钟前」（<60s 显示「刚刚」）。`ageSeconds = max(0, int(now_utc − ts))`，`stale = ageSeconds > 定义.freshness_threshold_sec`；响应时计算，**不入库**。
  - **四类数据的 ts 来源（必须明确）**：
    | quality | ts 来源 | 说明 |
    |---|---|---|
    | `REAL` | 设备上报时间戳优先；米家/ miIO 不提供时用**后端成功读取该属性的时刻** | 绝不用设备探测缓存时间冒充读数时间；读不到时间戳时在 note 标注「读取时」 |
    | `SIMULATED` | 仿真生成器固定采样槽（Asia/Shanghai 0/6/12/18 点）对应的 UTC 时间 | `SIM_SEED` 固定，跨进程可复现；不随请求时间漂移，因此「19 分钟前」只会出现在真实/手动数据上 |
    | `MANUAL` | 用户补录时填写的时间；未填则用提交时刻 | 按自然日聚合 |
    | `DERIVED` | 派生计算时刻（当前时间），依据 `maintenance_tasks.next_due_on` | 每次请求按当前时间重算，ts=now 但 note 注明推算依据 |
  - `DashboardService.summary()` 同口径：`metrics` 中每个指标附带 `ageSeconds`/`stale`，`trend` 数组每条同样带；新增顶层 `freshness: {asOf, thresholds:{key:sec}}` 供前端统一展示。
- `backend/app/services/dashboard_service.py`
  - `metrics` 保留原有 6 个字段；**新增** `metricGroups: [{key,label,items:[{reading,quality}]}]`，按 `TANK/INDOOR/OUTDOOR` 分组。
  - 新增 `targetBands: {key: band}`，保留原 `targetBand`。
- `backend/app/services/alert_service.py`
  - 水温越界阈值从注册表 `thresholds` 读取（仍支持 `app_settings.alert_rules` 覆盖）；告警 `metric` 字段使用语义 key；保留 `WATER_TEMP_LOW/HIGH` code 不变。
  - 增加 `metric` 级别去重：同一 key 同一 level 只出一条。
  - `is_simulation=True` 时仍整体不告警；**新增**：若某指标 `quality=SIMULATED` 但全局非仿真，也不对该指标告警。

### 3.5 读取链路时序图（Mermaid）

```mermaid
sequenceDiagram
    autonumber
    participant FE as DashboardPage / TrendChart
    participant API as /api/readings
    participant RS as ReadingService
    participant REG as MetricRegistry
    participant M as DataSourceManager
    participant BR as BindingResolver
    participant CL as MijiaCloudSource
    participant SI as SimulationSource

    FE->>API: GET /api/readings?metric=INDOOR_TEMP&days=30
    API->>RS: trend("INDOOR_TEMP", 30)
    RS->>REG: expand("INDOOR_TEMP")
    REG-->>RS: [INDOOR_TEMP, AIR_TEMP]
    RS->>M: read_semantic_metric("INDOOR_TEMP", since, until)
    M->>REG: canonical("INDOOR_TEMP")
    M->>BR: resolve("INDOOR_TEMP")
    BR-->>M: [LAN 温湿度计(temp,primary), CLOUD 温湿度计(temperature,priority=200)]
    M->>CL: read_metrics(..., property_key="temperature", device_id=did)
    CL-->>M: [Reading(quality=REAL, metric=AIR_TEMP)]
    M->>M: scale/offset → metric=INDOOR_TEMP, binding_id=...
    alt 主绑定失败（超时 / 属性不存在）
        M->>M: _record_failure(LAN) → 尝试下一候选
    end
    M->>M: _dedupe_and_sort()
    M-->>RS: List[Reading]
    RS-->>API: {items, definitions, groups, targetBand}
    API-->>FE: {code:0, data:{...}}
    FE->>FE: 按字典 label/color 渲染室内温度曲线
```

---

## 4. REST API 增量

> 全部沿用 `{code, data, message}` 信封与 camelCase；以下均为**新增**接口，原有 30 条接口路径与主体响应保持不变（仅增加可选字段）。

| # | 方法 | 路径 | 请求体 / 参数 | 响应 `data` | 状态码 |
|---|---|---|---|---|---|
| 31 | GET | `/api/metrics/dictionary` | — | `{version, groups:[{key,label,metrics:[MetricDefinitionDTO]}], aliases:{}}` | 200 |
| 32 | GET | `/api/metric-bindings` | — | `{items: MetricBindingDTO[]}`，按语义 key / primary / priority 排序 | 200 |
| 33 | GET | `/api/metric-bindings/options` | — | `BindingOptionsDTO`；**无凭证时 `sources:[]`，不列仿真虚拟设备/virtualProperties**；只返回当前账户已配置真实来源发现的设备 | 200 |
| 34 | POST | `/api/metric-bindings` | `MetricBindingCreate` | `MetricBindingDTO` | 201 / 400 / 409 |
| 35 | PUT | `/api/metric-bindings/{id}` | `MetricBindingUpdate`（部分字段） | `MetricBindingDTO` | 200 / 404 |
| 36 | DELETE | `/api/metric-bindings/{id}` | — | `{deleted:true}` | 200 / 404 |
| 37 | POST | `/api/metric-bindings/{id}/set-primary` | — | `MetricBindingDTO`（同 key 其他绑定自动取消 primary） | 200 / 404 |
| 38 | POST | `/api/metric-bindings/reset` | — | `{items: MetricBindingDTO[]}`（恢复默认绑定） | 200 |
| 49 | GET | `/api/metric-definitions` | — | `{items: MetricDefinitionDTO[], groups: MetricGroupDTO[]}` | 200 |
| 50 | POST | `/api/metric-definitions` | `MetricDefinitionCreate`（v1.1 可自定义 key） | `MetricDefinitionDTO` | 201 / 400 / 409 |
| 51 | PUT | `/api/metric-definitions/{key}` | `MetricDefinitionUpdate` | `MetricDefinitionDTO` | 200 / 404 |
| 52 | DELETE | `/api/metric-definitions/{key}` | — | `{deleted:true}`；`is_system=true` 返回 3001 | 200 / 404 / 409 |
| 53 | POST | `/api/metric-groups` | `{key,label,sortOrder}` | `MetricGroupDTO` | 201 / 400 / 409 |
| 54 | DELETE | `/api/metric-groups/{key}` | — | `{deleted:true}`；组内仍有指标时 3001 | 200 / 404 / 409 |

> 接口 49–54 使「不限于图中这些」落地：用户可在设置页新增指标 key/分组，无需改代码；新增后字典即时刷新，绑定表单与趋势图自动出现该指标。

**DTO 定义（新增 `backend/app/schemas/metric.py`）**

```python
class MetricDefinitionDTO(CamelModel):
    key: str; label: str; unit: str; group: str; group_label: str
    color_token: str; target_band: dict | None; reference_band: dict | None
    thresholds: dict | None; deprecated: bool; canonical_key: str | None; aliases: list[str]
    value_type: str = "NUMBER"        # NUMBER/PERCENT/ENUM/GAUGE
    display_rule: str = "plain"       # plain/progress/countdown
    freshness_threshold_sec: int = 900
    source_hint: str = "DEVICE"
    is_system: bool = False; enabled: bool = True; sort_order: int = 0

class ReadingOutDTO(ReadingDTO):     # v1.1 新鲜度（仅出参）
    age_seconds: int = 0
    stale: bool = False

class MetricBindingCreate(CamelModel):
    semantic_key: str                 # 注册表校验，非法 400
    source_kind: SourceKind
    source_device_id: str | None = None
    property_key: str                 # 必填
    label: str | None = None
    unit: str | None = None
    scale_factor: float = 1.0
    offset: float = 0.0
    enabled: bool = True
    priority: int = 100
    is_primary: bool = False

class MetricBindingUpdate(CamelModel):  # 全部 Optional
    ...

class MetricBindingDTO(CamelModel):
    id: int; semantic_key: str; source_kind: SourceKind
    source_device_id: str | None; property_key: str; label: str | None
    unit: str; scale_factor: float; offset: float
    enabled: bool; priority: int; is_primary: bool
    metric_label: str | None = None   # 冗余下发，前端少查一次字典
    group: str | None = None
```

**对现有 API 的兼容影响（必须遵守）**

- `GET /api/readings`：`metric` 参数扩展为接受注册表所有 key（含自定义 key 与别名）；响应 `items[]` 增加可选 `propertyKey`、`bindingId`、`ageSeconds`、`stale`（仅新增字段，旧字段不变）；`targetBand` 保留，新增 `definitions`。`quality` 新增可选 `DERIVED`（推算），旧前端遇到未知 quality 应回退显示原名，不得崩溃。
- `GET /api/readings/latest`：新增 key 直接作为 `metrics` 的动态字段；`waterTemp/ph/tds` 三个旧字段保留。
- `GET /api/dashboard/summary`：`metrics` 与 `trend` 字段保持原结构；新增 `metricGroups`、`targetBands`、`freshness`；`metrics.*` 下每个指标与 `trend[]` 每条记录增加可选 `ageSeconds`/`stale`（旧字段不变，旧前端可忽略）。
- 错误码沿用：非法 semantic key → `1001`；重复绑定 → `3001`。
- 凭证相关零改动：`options` 只返回设备 id/名称/属性名与脱敏样例值，**绝不返回 IP/token/服务凭证**。
- 路由注册：新增 `backend/app/api/metrics.py` 与 `metric_bindings.py`，在 `api/router.py` 中 include 两条路由；无需改 `main.py`。

---

## 5. 前端增量

### 5.1 新增 / 修改文件清单

| 状态 | 文件 | 职责 / 改动 |
|---|---|---|
| 🆕 | `frontend/src/types/metric.ts` | `MetricKey/MetricDefinition/MetricGroup/MetricBinding/BindingOptions` 类型 + `FALLBACK_METRIC_DICTIONARY` 兜底常量（与后端表一致） |
| 🆕 | `frontend/src/api/metricBindings.ts` | `dictionary()`、`list()`、`options()`、`create()`、`update()`、`remove()`、`setPrimary()`、`reset()` |
| 🆕 | `frontend/src/store/useMetricStore.ts` | zustand：字典/绑定/选项缓存、`labelOf/colorOf/groupOf`、`refresh()`、`invalidate()` |
| 🆕 | `frontend/src/components/datasource/MetricBindingEditor.tsx` | 绑定区块：四段级联下拉 + 表单 + 列表 + 冲突提示 + 恢复默认 |
| 🆕 | `frontend/src/components/datasource/BindingOptionSelect.tsx` | 「来源 → 设备 → 属性」级联选择（从 `/options` 取数据；仿真/手动显示为无设备） |
| ✏️ | `frontend/src/pages/DataSourcePage.tsx` | 在「09 运行模式」之后追加 `SectionHeading number="10" title="指标绑定"` + `<MetricBindingEditor/>`；原有区块编号不变 |
| ✏️ | `frontend/src/types/reading.ts` | `MetricType` 改为兼容别名（`export type MetricType = string`）；`Reading` 增 `propertyKey?`、`bindingId?`；保留 `METRIC_LABEL/METRIC_COLOR` 作为兜底常量，组件优先用字典 |
| ✏️ | `frontend/src/components/charts/TrendChart.tsx` | 新增可选 props `metricKeys?: string[]`、`definitions?: MetricDefinition[]`、`group?: string`；折线由 `metricKeys.map()` 动态生成，`yAxisId` 按单位分组（°C/W/ppm 用 main，pH 与 % 用副轴）；`ReferenceArea` 仅对带 targetBand 的 key 绘制；tooltip 用 `labelOf(key)` |
| ✏️ | `frontend/src/pages/DashboardPage.tsx` | 趋势区块增加分组 Tab（鱼缸内 / 室内 / 室外），按字典 `group` 过滤 metricKeys 传给图表；主卡标题与单位取字典；次卡由字典动态生成（室内温度/湿度/室外温湿度），保留 pH/TDS/鱼只卡；移动端 Tab 横向滚动 |
| ✏️ | `frontend/src/api/readings.ts`（如存在） | 查询参数支持 `metric` 传新 key，无需其他改动 |
| ✏️ | `frontend/src/App.tsx` 或 `main.tsx` | 启动时调用 `useMetricStore.getState().loadDictionary()`（可放在 `useAppStore` 初始化旁） |
| 🆕 | `frontend/src/hooks/useMetrics.ts`（可选） | 封装 `useMetric(label)` 便捷 hook；若 store 已够用可省略 |
| 🆕 | `frontend/src/components/common/FreshnessLabel.tsx` | 通用「N 分钟前」标签：按 `ageSeconds` 显示「刚刚/N 分钟前/N 小时前」，`stale` 用弱文色 + 小圆点，不闪烁 |
| 🆕 | `frontend/src/components/common/MetricGauge.tsx` | 按 `value_type/display_rule` 通用渲染：数字卡、百分比进度条（滤芯寿命 5%）、剩余时间 countdown（108 h）；颜色取 `color_token` |
| 🆕 | `frontend/src/components/datasource/MetricDefinitionEditor.tsx` | 配置驱动：新增/编辑自定义指标 key、显示名、单位、分组、value_type、阈值、新鲜度阈值；系统定义禁止删除但可改名/阈值 |
| ✏️ | `frontend/src/utils/format.ts` | 增加 `formatAge(ageSeconds)` 与 `formatCountdown(hours)` |

### 5.2 指标绑定区块交互（数据源设置页）

```
10 / 指标绑定
┌───────────────────────────────────────────────────────────────┐
│ 语义指标 [室内温度 ▾]   ← 来自字典，分组显示 optgroup          │
│ 数据来源 [米家云端 ▾] → 设备 [温湿度计 A ▾] → 属性 [temperature ▾]│
│ 显示别名 [________]  单位 [°C]  缩放 [1.0]  偏移 [0.0]         │
│ 优先级 [100]  [设为首选]  [启用]   [＋ 添加绑定]                │
├───────────────────────────────────────────────────────────────┤
│ （无凭证时本列表为空，仅显示「请先配置数据源」引导，无仿真占位行）│
│ 室内温度   ● 米家云端 · 温湿度计A.temperature 首选       [编辑][删]│
│ 室外湿度   ○ 局域网 · sensor-2.humidity      优先级 200  [设为首选]│
│ ⚠ temperature 已绑定 2 个语义指标（室内温度、室外温度）         │
│ [恢复默认绑定]                                                │
└───────────────────────────────────────────────────────────────┘
```

交互约束：
- 级联下拉的设备/属性来自 `/api/metric-bindings/options`，**不展示凭证值**；**无凭证时该接口返回空 `sources:[]`，下拉无仿真虚拟属性可选，绑定表单显示「请先配置数据源凭证」引导，不允许创建仿真占位绑定**。趋势图的仿真历史数据是独立的数据演示，不在此处作为可选项出现。
- 「设为首选」调用 `POST /set-primary`，列表即时刷新；同一语义指标只有一个金色圆点。
- 保存后调用 `BindingResolver.invalidate()`（服务端在 CRUD 中自动失效），并触发仪表盘 `refetch()`。
- 冲突提示为弱警告色 `--warn`，不用危险色；禁用高饱和动效，保持编辑风。

### 5.3 仪表盘分组展示与移动端

- 桌面：趋势卡片顶部一行细线 Tab，Tab **由字典 groups 动态生成**（默认鱼缸内/室内/室外/设备/耗材，用户可新增组），选中项为暖金下划线；标题沿用 `02 / 水质趋势` 编号风格。
- 次卡：按当前分组字典过滤，渲染形态由 `value_type/display_rule` 决定；温湿度类显示大数字 + `FreshnessLabel`（示例：户外 19.0°C · 19 分钟前、家里 20.4°C、水温 23.0°C）；耗材类显示 `MetricGauge`（滤芯寿命 5% 进度条 + 剩余 108 h）。卡片右下角显示来源标识（真实/仿真/手动/推算，取 `quality`）与 stale 状态点。
- **这不是照搬用户示例图的样式**：示例图仅说明有哪些数据类型；视觉继续用深色墨底、衬线标题、细线分隔、暖金强调、无渐变发光。
- 移动端（<768px）：Tab 横向可滚动（不换行、不溢出）；卡片单列；趋势图沿用 `minWidth:560 + overflowX:auto`；绑定编辑页四段下拉改为纵向堆叠，按钮全宽；进度条与倒计时保持单行不折行。

---

## 6. 种子数据与迁移

### 6.1 默认绑定（新增 `backend/app/services/binding_seed.py`，或并入 `seed_service.py`）

| semantic_key | source_kind | source_device_id | property_key | primary | priority |
|---|---|---|---|---|---|
| WATER_TEMP | SIMULATION | NULL | WATER_TEMP | ✅ | 100 |
| PH | SIMULATION | NULL | PH | ✅ | 100 |
| TDS | SIMULATION | NULL | TDS | ✅ | 100 |
| INDOOR_TEMP | SIMULATION | NULL | AIR_TEMP | ✅ | 100 |
| INDOOR_HUMIDITY | SIMULATION | NULL | HUMIDITY | ✅ | 100 |
| OUTDOOR_TEMP | SIMULATION | NULL | OUTDOOR_TEMP | ✅ | 100 |
| OUTDOOR_HUMIDITY | SIMULATION | NULL | OUTDOOR_HUMIDITY | ✅ | 100 |
| FILTER_LIFE_PERCENT | SIMULATION | NULL | FILTER_LIFE_PERCENT | ✅ | 100 |
| FILTER_REMAINING_HOURS | SIMULATION | NULL | FILTER_REMAINING_HOURS | ✅ | 100 |

仿真源需相应生成寿命基线（例如衰减缓慢的 82% 与 108 h，固定种子可复现）供**趋势图历史演示**。这些 SIMULATION 绑定仅为趋势数据服务：`/api/metric-bindings/options` 与 `/api/custom-switches/options` **不得把它们列为可绑定目标**，无凭证时选项接口一律返回空；前端绑定表单也不展示仿真虚拟设备。
> 配置真实凭证后，用户在设置页把「室内温度 → 云端/局域网设备属性」设为首选即可覆盖；仿真绑定保留为自动回退候选（失败时自动落仿真且 quality=SIMULATED）。这正好满足「凭证缺失时开箱演示、配置后显示真实数据」。

**定义种子**：`metric_definition_seed` 写入 2.2 全部 13 条指标定义与 5 个默认分组（TANK/INDOOR/OUTDOOR/DEVICE/CONSUMABLE），`is_system=1`；只在缺失时插入，不覆盖用户对显示名/阈值/单位的自定义修改。

### 6.2 已有数据库兼容（关键）

`create_all()` **不会修改已存在的表**，因此 `db/init_db.py` 启动时需在 ORM 查询前执行轻量迁移：

```python
def _ensure_columns(conn, table: str, columns: dict[str, str]) -> None:
    existing = {row[1] for row in conn.execute(text(f"PRAGMA table_info({table})"))}
    for name, ddl in columns.items():
        if name not in existing:
            conn.execute(text(f"ALTER TABLE {table} ADD COLUMN {name} {ddl}"))

# 调用：_ensure_columns(conn, "readings", {
#     "property_key": "VARCHAR(64)", "binding_id": "INTEGER",
# })
```

- `metric_bindings` 表由 `create_all()` 自动建表；无需手工迁移。
- 种子幂等：新增独立 setting key `metric_binding_seed_version="1"`；启动时若 `metric_bindings` 表为空则插入默认绑定。**不改动原 `seed_version="1"`**，避免已有库重跑全量种子。
- 旧数据：`AIR_TEMP`/`HUMIDITY` 记录通过注册表别名自动归入室内组，无需 UPDATE；如需彻底规范化可提供一次性脚本（P1，非必需）。
- 仿真基线：已有库中的 30 天 `WATER_TEMP/PH/TDS/AIR_TEMP` 数据不足室外组 → 新库 seed 生成全指标；旧库可在首次进入室外 Tab 时由 `read_semantic_metric` 实时生成（不入库），无需回填。

---

## 7. 增量任务分解（面向正在实现中的工程师）

> 前提：T01–T05 的实现已进行中。以下 4 个增量任务按依赖排序，**尽量只改必要文件**；I01 与 I03 可并行。

### I01 · 注册表与绑定数据层（P0，依赖：现有代码中 T02 已完成部分）

- **新增**：`backend/app/metrics/__init__.py`、`backend/app/metrics/registry.py`、`backend/app/models/metric_binding.py`、`backend/app/repositories/metric_binding_repo.py`、`backend/app/schemas/metric.py`、`backend/app/services/binding_seed.py`，以及**与自定义开关共享**的 `backend/app/bindings/{__init__,target,resolver,discovery}.py`（详见 `DEVICE_SWITCH_DESIGN.md` 第 2.2 节）
- **修改**：`backend/app/models/enums.py`（`MetricType` 增加 `INDOOR_TEMP/INDOOR_HUMIDITY/OUTDOOR_TEMP/OUTDOOR_HUMIDITY`；`METRIC_UNITS` 同步）；`backend/app/models/reading.py`（2 字段 + 长度）；`backend/app/models/__init__.py`、`backend/app/repositories/__init__.py`、`backend/app/schemas/__init__.py`（导出）；`backend/app/db/init_db.py`（列迁移 + 绑定种子）；`backend/app/datasources/simulation.py`（新仿真指标与 `sim-thermo` 设备）
- **验收**：新库/旧库启动均不报错；`REGISTRY.dictionary()` 拿到 13 条定义与 5 个分组；`metric_bindings` 有 9 条默认绑定；旧 `.db` 增加两列后原有查询正常。

### I02 · 读取链路、告警与 API（P0，依赖 I01）

- **新增**：`backend/app/api/metrics.py`、`backend/app/api/metric_bindings.py`
- **修改**：`backend/app/datasources/base.py`（Protocol/Reading 增字段）、`manager.py`（`read_semantic_metric` + 去重）、`cloud.py`（property_key 精确读取 + 设备属性）、`lan.py`（property_key 精确读取）、`backend/app/services/reading_service.py`、`alert_service.py`、`dashboard_service.py`、`backend/app/schemas/reading.py`、`backend/app/schemas/dashboard.py`、`backend/app/api/readings.py`、`backend/app/api/router.py`
- **验收**：新增 8 条 API 可用；`?metric=INDOOR_TEMP` 返回室内曲线；把室内温度绑到不存在的属性后能自动回退下一候选再落仿真；仿真数据不告警；旧 `?metric=WATER_TEMP` 与 `/dashboard/summary.metrics` 响应不变。

### I03 · 前端字典与绑定 UI（P0，依赖 I01 的字典契约；可与 I02 并行）

- **新增**：`frontend/src/types/metric.ts`、`frontend/src/api/metricBindings.ts`、`frontend/src/store/useMetricStore.ts`、`frontend/src/components/datasource/MetricBindingEditor.tsx`、`frontend/src/components/datasource/BindingOptionSelect.tsx`
- **修改**：`frontend/src/pages/DataSourcePage.tsx`、`frontend/src/types/reading.ts`、`frontend/src/components/charts/TrendChart.tsx`、`frontend/src/pages/DashboardPage.tsx`、`frontend/src/App.tsx`（或 `main.tsx`）
- **验收**：设置页第 10 区块可完成一次绑定（含设首选/删除/恢复默认）；仪表盘三个分组 Tab 正常切换、曲线颜色与标签来自字典；断掉字典接口时使用兜底常量仍可渲染；1280/768/<768 无溢出。

### I04 · 联调、测试与文档（P0，依赖 I02、I03）

- **新增**：`backend/tests/test_metric_bindings.py`（默认绑定、别名展开、优先级、失败降级、禁用库不崩、API 信封）
- **修改**：`docs/API.md`（追加 31–38）、`docs/ARCHITECTURE.md`（追加「增量设计见 METRIC_BINDING_DESIGN.md」一行）、`README.md`（绑定用法）、`frontend/src/theme/tokens.ts`（如需 token 映射补充）
- **验收**：pytest 全绿；`npm run build` 零错误；空 `.env` 全新启动三组均有 30 天数据且徽标为演示模式；配置凭证后把室内温度切到真实设备，趋势图 quality 变 REAL 且来源标识同步；Docker/CI 产物不受影响。

### I05 · 配置驱动定义、寿命指标与新鲜度（P0，v1.1 新增，依赖 I01；建议与 I02 合并推进）

- **新增**：`backend/app/models/metric_definition.py`、`backend/app/models/metric_group.py`、`backend/app/repositories/metric_definition_repo.py`、`backend/app/schemas/metric_definition.py`、`backend/app/services/metric_definition_service.py`、`backend/app/services/derivation_service.py`（维护周期→寿命推导）、`backend/app/api/metric_definitions.py`；前端 `frontend/src/components/common/FreshnessLabel.tsx`、`MetricGauge.tsx`、`frontend/src/components/datasource/MetricDefinitionEditor.tsx`
- **修改**：`backend/app/metrics/registry.py`（改为 DB 缓存 + invalidate）、`backend/app/models/enums.py`（`DataQuality.DERIVED`）、`backend/app/datasources/simulation.py`（寿命基线序列）、`backend/app/services/reading_service.py`（推导 + ageSeconds/stale）、`backend/app/schemas/reading.py`、`backend/app/api/router.py`、`docs/API.md`（49–54）
- **验收**：用户可在设置页新增一个 `CUSTOM_*` 指标与分组，绑定后趋势图出现该曲线且无需改代码；滤芯寿命显示进度条与「剩余 108 h」；温湿度卡显示「19 分钟前」且陈旧项有弱提示；系统定义不可删除、用户改动在重启后保留。

### 增量任务依赖图

```mermaid
graph LR
    I01["I01 注册表与绑定数据层"] --> I02["I02 读取链路/告警/API"]
    I01 --> I03["I03 前端字典与绑定 UI"]
    I01 --> I05["I05 配置驱动定义/寿命/新鲜度"]
    I05 --> I02
    I02 --> I04["I04 联调测试与文档"]
    I03 --> I04
    I05 --> I04
```

---

## 8. 待明确事项（增量）

| # | 事项 | 当前处理 | 需确认 |
|---|---|---|---|
| M1 | 米家温湿度计的真实属性键名（`temperature`/`temp`/`humidity`/`relative_humidity`…） | 注册表提供常见候选 + 用户可在绑定表单直接填写任意 key，适配器按 key 精确取值 | 用户提供设备型号后联调补充 |
| M2 | 「室外温度」是否需要独立设备还是复用室内传感器 | 默认仿真绑定，真实设备由用户自行绑定 | 用户 |
| M3 | 是否允许自定义新增语义 key（超出注册表） | **v1.1 已支持**：`metric_definitions` / `metric_groups` 表 + CRUD，注册表改为 DB 驱动；代码种子只是默认值 | 自定义 key 命名规范建议 `CUSTOM_` 前缀 |
| M4 | 单位换算的复杂场景（°F、露点计算） | 提供 `scale_factor/offset` 线性换算；非线性公式不做 | 用户 |
| M5 | 绑定变更后是否回溯历史数据 | v1 不回溯；历史 readings 保留写入时的语义 key 与 property_key 快照 | 用户 |
| M6 | 目标带只对 WATER_TEMP 生效 | 注册表 `target_band` 可为其他 key 扩展，趋势图自动按字典画 ReferenceArea | 用户是否需要室温舒适带 |
| M7 | 寿命指标来源优先级 | 设备属性 > 手动录入 > 维护周期推算（`quality=DERIVED`），推算结果注明来源不伪装真实 | 用户是否有米家滤芯寿命属性 |
| M8 | 「N 分钟前」的陈旧阈值 | 温度/湿度 15 分钟、寿命 24 小时，可在指标定义中改 `freshnessThresholdSec` | 用户可接受默认值 |

---

**文档结束** · 架构师：高见远（Gao）· 本增量设计不修改任何实现代码；与 `ARCHITECTURE.md` 冲突处以本文档的增量条款为准。
