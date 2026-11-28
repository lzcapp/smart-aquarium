# 智能插座自定义开关增量设计（DEVICE SWITCH DESIGN v1.2 · 最终修订）

> **v1.2 硬性变更（覆盖 v1.0/v1.1 的仿真占位策略）**：用户明确「无凭证时不展示、隐藏，不需要占位展示」。因此：seed **不再写入任何仿真开关**；`/api/custom-switches/options` 与 `/api/metric-bindings/options` 无凭证时**不列仿真虚拟设备**；前端空列表显示「未配置数据源 / 前往设置」引导；设备读不到显示 UNKNOWN 或隐藏，不猜值。仪表盘趋势图的仿真历史数据按 team-lead 当前边界**保留**（这是数据演示，不是设备占位）。
> **字段命名以 team-lead 指定为准**：`control_kind`、`options_json`、`current_value`；API 路径以 `/api/custom-switches/...` 为准，旧 `/api/switches/...` 仅作兼容别名。
> **账户隔离**：`owner_id` 不再是写死的 1，而是登录用户 id；凭证改为每账户加密存储。详见 `docs/MULTIUSER_DESIGN.md`。
> **关联**：氨氮/亚硝酸盐、健康分、周报、异常检测、维护记录见 `docs/INSIGHT_FEATURES_DESIGN.md`；领域模块与类型化事件见 `docs/DOMAIN_MODEL_DESIGN.md`。

> **v1.1 更新（用户补充「数据源与设备类型」示例图）**：图只说明有哪些数据类型（鱼缸插座/鱼缸开关/米家鱼缸灯/水泵二档/风扇/加热棒、户外与家里与水温温度、滤芯寿命 5% 与剩余 108 h），**不是 UI 参考**；UI 继续深色编辑风自研。本次新增：控制能力模型 `switch`（开/关）/ `level`（档位、枚举值）/ `gauge`（只读量表）、CommandResult 兼容、分类图标扩展、**配置驱动可自定义设备类型**，以及数据新鲜度展示。指标侧对应更新见 `METRIC_BINDING_DESIGN.md` v1.1。

> 架构师：高见远（Gao）· 用户需求：「还可以智能插座，例如设置自定义开关：鱼缸、加温棒、氧气泵、风扇等」
> 性质：与 `docs/METRIC_BINDING_DESIGN.md` 并列的增量设计；两文档互相引用，共同构成对当前实现的最小变更。
> 不变约束：SQLite、API 信封 `{code,data,message}`、camelCase、仿真不伪装真实、深色编辑风 + 移动端可用、Docker/CI 交付物不变；owner_id 与凭证归属已按 `MULTIUSER_DESIGN.md` 升级。

---

## 0. 结论摘要

| 决策 | 结论 | 一句话理由 |
|---|---|---|
| 存哪里 | **新建 `custom_switches` 表**，不扩展 `devices` | `devices` 是数据源探测缓存，会被 `upsert()` 按 (source_kind, external_id) 覆盖；用户命名/图标/排序会被刷新冲掉 |
| 与指标绑定的关系 | **不合并成一张 entity_bindings 表**；抽取共享的 `BindingTarget` + `BindingResolver` 基类 + `/options` 发现接口 + 前端「选择绑定目标」组件 | 两者生命周期与基数不同（指标=多候选回退，开关=一对一用户实体+排序），合并会引入大量可空字段与判别列；共享基础设施即可避免重复造轮子 |
| 控制入口 | 新增 `POST /api/custom-switches/{id}/command`（面向用户语义开关），**保留原 `POST /api/devices/{id}/command` 不变** | 原接口继续给原始设备/仪表盘用，零破坏 |
| 状态回读 | 复用 `DataSourceManager.read_devices()` 的结果，按 `external_id` 匹配，用可配置的 `state_property` 解析 | 不新增 SDK 调用，不增加 15s 轮询压力 |
| 凭证 | 只存 `source_kind + external_id + config_ref`（环境变量引用名），**绝不存 IP/token** | 与既有安全约束一致 |
| 无凭证隐藏（v1.2 覆盖旧策略） | **seed 不写任何仿真开关**；无凭证时开关列表为空、选项接口不列虚拟设备、前端显示引导空状态；设备读不到显示 UNKNOWN | 不展示占位卡片，不猜测状态；趋势图仿真历史按边界保留 |

### 0.1 无凭证行为契约（硬性，验收逐条核对）

1. **列表为空**：`GET /api/custom-switches` 在无凭证时返回 `items: []`；`switch_seed` 不写任何 `custom_switches` 行，不存在 sim-light/sim-heater/sim-aerator/sim-fan 等占位卡。
2. **选项为空**：`GET /api/custom-switches/options` 无凭证时返回 `sources: []`，不返回仿真虚拟设备/属性；只列当前账户已配置真实来源发现的设备。
3. **前端空状态**：DevicesPage 显示「未配置数据源 / 前往设置」引导按钮，不回退原 DeviceGrid、不显示任何仿真开关卡。
4. **状态不猜测**：读不到时 `current_value=NULL`、`runtime_state=UNKNOWN`，前端显示「未知」或隐藏，不填仿真值、不沿用旧值。
5. **趋势图例外**：仪表盘趋势图的仿真历史数据**保留**（数据演示，不是设备占位），不在本契约隐藏范围内。
6. **配置后添加**：只有真实凭证配置成功后，用户才可通过「新增开关」或 `/api/custom-switches/import` 自行创建开关。

---

## 1. 数据模型取舍与增量

### 1.1 为什么新建 `custom_switches` 而不扩展 `devices`

当前 `devices` 表的实际角色（见 `repositories/device_repo.py: upsert()` 与 `services/device_service.py: list_devices()`）：
- 行由 `DeviceRepo.upsert()` 按 `(owner_id, source_kind, external_id)` 覆盖更新；
- 运行时列表来自 `DataSourceManager.read_devices()` 的实时探测，`devices` 表只是元数据缓存；
- 一条原始设备可能有多个用户语义（例如同一个插座被叫「加温棒」，同时其功率被绑到 `POWER_W` 指标）。

若把 name/icon/category/sort_order 塞进 `devices`：每次探测刷新都会覆盖用户改名；无法表达「同一插座多个语义别名」；`sort_order` 与探测顺序冲突。因此**新建表 + 软引用**。

### 1.2 新表 `custom_switches`（新增 `backend/app/models/custom_switch.py`）

| 字段 | 类型 | 约束 / 说明 |
|---|---|---|
| id | INTEGER | PK, AUTOINCREMENT |
| owner_id | INTEGER | NOT NULL，**v1.2 起为真实登录用户 id**（多账户见 `MULTIUSER_DESIGN.md`；迁移期兼容旧值 1） |
| name | VARCHAR(80) | NOT NULL，用户自定义名（鱼缸灯/加温棒/氧气泵/风扇…） |
| icon_key | VARCHAR(32) | NOT NULL DEFAULT 'power'，来自图标目录（见 2.1，v1.1 支持自定义 key） |
| category | VARCHAR(32) | NOT NULL DEFAULT 'OTHER'；SOCKET/TANK_SWITCH/LIGHT/HEATER/AERATOR/FAN/PUMP/FILTER/FILTER_LIFE/OTHER（v1.1 可由 `switch_categories` 表扩展） |
| control_kind | VARCHAR(16) | NOT NULL DEFAULT 'SWITCH'；`SWITCH`（开/关）/ `LEVEL`（档位、枚举值）/ `GAUGE`（只读量表，如滤芯寿命） |
| options_json | TEXT | NULL，档位定义 JSON `[{value:2,label:"二档"},{value:1,label:"一档"},{value:0,label:"关闭"}]`；仅 LEVEL 模式必填 |
| value_unit | VARCHAR(16) | NULL，档位/量表单位（如 `%`、`h`、`档`） |
| gauge_metric_key | VARCHAR(48) | NULL，GAUGE 模式绑定的语义指标 key（如 `FILTER_LIFE_PERCENT`），优先于原始属性读数 |
| current_value | VARCHAR(48) | NULL，最后回读的档位/状态值（如 `2`、`ON`、`5`）；**回读失败写 NULL 并显示 UNKNOWN，绝不填仿真值** |
| source_kind | VARCHAR(16) | NOT NULL；CLOUD / LAN / MANUAL / SIMULATION；**v1.2 起无凭证时不得创建 SIMULATION 占位开关** |
| external_id | VARCHAR(120) | NULL，云端 did / LAN external_id / 仿真设备 id |
| config_ref | VARCHAR(64) | NULL，仅环境变量引用名（如 `LAN_DEV_1`），不存 IP/token |
| command_map_json | TEXT | NULL，JSON `{"ON":"on","OFF":"off","SET_LEVEL":"set_level"}`；空则适配器用默认映射 |
| state_property | VARCHAR(64) | NOT NULL DEFAULT 'state'，状态回读属性名 |
| power_property | VARCHAR(64) | NOT NULL DEFAULT 'powerW' 或 LEVEL 模式的 `level`，读数属性名 |
| freshness_threshold_sec | INTEGER | NOT NULL DEFAULT 900，状态陈旧阈值；DTO 据此计算 stale |
| typical_power_w | REAL | NOT NULL DEFAULT 0，展示参考功率（无实时值时用） |
| enabled | BOOLEAN | NOT NULL DEFAULT 1 |
| sort_order | INTEGER | NOT NULL DEFAULT 0，升序展示 |
| note | TEXT | NULL |
| created_at / updated_at | TEXT(32) | NOT NULL，ISO8601 UTC |

**约束与索引**
- `UniqueConstraint("owner_id","name", name="uq_custom_switch_name")` —— 重名返回 409（避免用户混淆）。
- `Index("idx_switch_order","owner_id","enabled","sort_order","id")`。
- **不设外键**指向 `devices`（同一 external_id 可能尚未被探测到，或仅存在于云端动态列表）；软引用允许「先配置开关、后配置凭证」。

### 1.3 与三张现有表的关系

| 关系 | 说明 |
|---|---|
| `custom_switches` ⇢ `devices` | 软引用 `(source_kind, external_id)`；`devices` 是探测缓存，缺行不影响开关显示，只显示「设备未发现/离线」 |
| `custom_switches` ⇢ `metric_bindings` | 二者可指向同一 `(source_kind, external_id)`：开关负责 ON/OFF，指标绑定负责把该插座的 `powerW` 映射为语义指标；通过共享 `BindingTarget` 表达，无数据库外键 |
| `custom_switches` ⇢ `readings` | 无直接关系；功率历史仍按 `readings.source_device_id = external_id` 存储，开关卡片可选展示近 7 日耗电 |
| `owner_id` | 所有查询由 `BaseRepository` 统一过滤 1 |

### 1.4 控制能力模型：switch / level / gauge（v1.1 核心）

`DeviceCommand` 在原有 `ON`/`OFF` 基础上**新增** `SET_LEVEL` 与 `READ_GAUGE`（只读不写库）；`control_kind` 决定允许的命令集合。布尔向后兼容：旧请求体 `{command:"ON"}` 无需 value，仍按 SWITCH 模式处理。

| control_kind | 含义 | 控件 | 命令 | 回读 |
|---|---|---|---|---|
| `SWITCH` | 布尔开关（鱼缸灯、加热棒、风扇、鱼缸插座） | 打开 / 关闭 按钮 + 二次确认 | `ON` / `OFF`（经 command_map 映射） | `state_property` → ON/OFF/UNKNOWN |
| `LEVEL` | 多档位/枚举值（**水泵二档**、三档、模式） | 下拉框（档位来自 `options_json`，按 sort/value 排序） | `SET_LEVEL` + `value`（数字或枚举字符串） | `level` 属性回读当前档位 |
| `GAUGE` | 只读量表（**滤芯寿命 5%**、剩余 108 h、功率） | 进度条 / 倒计时 / 数字，**无控制按钮** | 无（后端拒绝非只读命令，返回 1001） | 优先 `gauge_metric_key` 走指标绑定链路，其次 `power_property` 原始属性 |

**CommandResult 向后兼容（只增字段，不改旧字段语义）**
```python
@dataclass(slots=True)
class CommandResult:
    ok: bool                      # 保留
    device_id: str                # 保留
    command: str                  # 保留：ON/OFF/SET_LEVEL/RUN_SCENE
    message: str                  # 保留
    executed_at: datetime         # 保留
    simulated: bool = False       # 保留：仿真绝不伪装真实
    # v1.1 新增，全部可选，旧前端忽略即可
    requested_value: str | float | None = None   # 用户请求档位（如 2）
    actual_value: str | float | None = None      # 设备回读档位；回读失败为 None 且不谎报成功档位
    level_label: str | None = None               # 「二档」，由 options_json 映射
    mode: str = "SWITCH"                         # SWITCH/LEVEL/GAUGE
```
`to_dict()` 输出 camelCase：`requestedValue/actualValue/levelLabel/mode`。旧 `/api/devices/{id}/command` 继续只返回旧字段 + `mode='SWITCH'`，不破坏现有前端。

**适配器最小扩展**：`DataSource.control_device(device_id, command, value=None)`（`value` 新增且默认 None）；`MijiaCloudSource` 调 `set_prop(did, prop, value)`；`MijiaMiIOSource` 若设备不支持档位则抛明确异常 → 由共享 resolver 回退仿真并返回 `simulated=true`；`SimulationSource.control_device` 记录 `actual_value=requested_value` 并回 `simulated=true`。

### 1.5 增量类图（Mermaid）

```mermaid
classDiagram
    direction TB
    class BindingTarget {
        +SourceKind source_kind
        +str source_device_id
        +str property_key
        +str config_ref
        +to_dict() dict
    }
    class ControlKind {
        <<enumeration>>
        SWITCH
        LEVEL
        GAUGE
    }
    class DeviceCommand {
        <<enumeration>>
        ON
        OFF
        SET_LEVEL
        READ_GAUGE
    }
    class CustomSwitch {
        +int id
        +int owner_id
        +str name
        +str icon_key
        +str category
        +ControlKind control_kind
        +str options_json
        +str current_value
        +str value_unit
        +str gauge_metric_key
        +SourceKind source_kind
        +str external_id
        +str config_ref
        +str command_map_json
        +str state_property
        +str power_property
        +float typical_power_w
        +bool enabled
        +int sort_order
        +str note
    }
    CustomSwitch --> ControlKind
    ControlKind ..> DeviceCommand : 映射命令
    class CustomSwitchRepo {
        +ordered(enabled_only) List~CustomSwitch~
        +reorder(ids) int
        +find_by_name(name) CustomSwitch
    }
    class CustomSwitchService {
        +list() dict
        +create(data) CustomSwitchDTO
        +update(id, data) CustomSwitchDTO
        +delete(id) bool
        +reorder(ids) dict
        +command(id, cmd) dict
        +batch(command, ids) dict
        +catalog() dict
        +energy(id, days) dict
    }
    class BindingResolver {
        <<shared base>>
        +resolve_target(target) DataSource
        +try_call(fn, fallback) Any
        +invalidate() None
    }
    class DataSourceManager {
        +read_devices() List~Device~
        +control_device(device_id, command) CommandResult
    }

    BindingResolver --> BindingTarget
    CustomSwitchService --> CustomSwitchRepo
    CustomSwitchService --> BindingResolver
    CustomSwitchService --> DataSourceManager
    CustomSwitchRepo --> CustomSwitch
    CustomSwitch ..> BindingTarget : 构造软引用
```

---

## 2. 分类 / 图标目录与绑定目标（协同基础设施）

### 2.1 自定义开关分类目录（新增 `backend/app/switches/__init__.py`、`catalog.py`）

| key | 中文 | 推荐 icon_key | 默认 control_kind | 对应图中元素 |
|---|---|---|---|---|
| `SOCKET` | 鱼缸插座 | `power`, `electrical_services` | SWITCH | 鱼缸插座（开） |
| `TANK_SWITCH` | 鱼缸开关 | `toggle_on`, `power` | SWITCH | 鱼缸开关（开） |
| `LIGHT` | 鱼缸灯 | `lightbulb`, `wb_incandescent`, `emoji_nature` | SWITCH | 米家鱼缸灯（关） |
| `PUMP` | 水泵/过滤泵 | `water`, `opacity` | **LEVEL** | 水泵（开）+「二档」下拉 |
| `FAN` | 风扇 | `toys`, `air` | SWITCH | 风扇（关） |
| `HEATER` | 加热棒 / 加温棒 | `whatshot`, `ac_unit` | SWITCH | 加热棒（关） |
| `AERATOR` | 氧气泵 | `air`, `bubble_chart` | SWITCH | 氧气泵 |
| `FILTER` | 过滤器 | `filter_alt` | SWITCH | 过滤设备 |
| `FILTER_LIFE` | 滤芯寿命 | `filter_alt`, `hourglass_empty` | **GAUGE** | 滤芯寿命 5% + 剩余 108 h |
| `OTHER` | 其他 | `power`, `electrical_services` | SWITCH | 自定义设备 |

**v1.1 配置驱动扩展**：新增 `backend/app/models/switch_category.py` 与表 `switch_categories`（`owner_id, key, label, icon_keys_json, default_control_kind, sort_order, enabled, is_system`，唯一 `(owner_id,key)`）。系统分类 `is_system=1` 只种子不覆盖用户改动，用户可新增 `CUSTOM_*` 分类/设备类型；`icon_key` 允许填任意 MUI Icons 名称，前端找不到对应图标时回退通用 `power`（不报错、不注入 HTML）。
`GET /api/custom-switches/catalog` 下发 `{categories:[{key,label,iconKeys,defaultControlMode}], icons:[{key,label}], commandMapDefaults:{"ON":"on","OFF":"off","SET_LEVEL":"set_level"}}`，完全由表驱动。前端图标只用 MUI Icons 单色线框，不引入新图标库、不堆叠大图标。

### 2.2 与指标绑定的协同方案（重点：避免重复造轮子）

两者本质相同：**「数据源原始实体/属性 → 用户语义」的映射**。但生命周期不同：
- `metric_bindings`：一个语义 key 可有 N 个候选来源，带 primary/priority，失败逐个回退，趋势需多源合并；
- `custom_switches`：一个用户开关对应一个目标实体，带 UI 排序/图标/分类，控制是一次性下发。

**因此不合并为一张 `entity_bindings` 表**（会产生大量条件可空字段、判别列与复杂唯一约束，且两侧查询模式完全不同）。改为共享以下四件基础设施：

1. **共享值对象 `BindingTarget`**（新增 `backend/app/bindings/__init__.py`、`target.py`）
   ```python
   @dataclass(frozen=True)
   class BindingTarget:
       source_kind: SourceKind
       source_device_id: str | None
       property_key: str | None = None
       config_ref: str | None = None
   ```
   `metric_bindings` 与 `custom_switches` 都在服务层构造它，再交给统一解析器；两侧数据库字段各自保持清晰。

2. **共享解析基类 `BindingResolver`**（新增 `backend/app/bindings/resolver.py`）
   - `resolve_target(target) -> DataSource | None`：按 `source_kind` 取 `DataSourceManager.sources[kind]`，校验 `credential_configured()` 与 `health()`；
   - `try_call(fn, fallback)`：统一「异常 → 记失败 → 回退仿真 → quality/simulated 标记保留」逻辑；指标绑定与开关控制共用，**不再各写一套 try/except**；
   - `invalidate()`：绑定/开关 CRUD 后统一清缓存。
   - 指标侧的 `BindingResolver`（`METRIC_BINDING_DESIGN.md` I01）改为继承此基类，只保留 `resolve(semantic_key)` 的候选排序逻辑。

3. **共享发现接口**：指标侧 `GET /api/metric-bindings/options`（33）与开关侧 `GET /api/custom-switches/options` 均由同一函数 `describe_binding_targets()`（`backend/app/bindings/discovery.py`）生成 `{sources:[{kind,name,configured,devices:[{id,name,properties:[...]}]}],virtualProperties}`。开关侧只是过滤出具备 ON/OFF 能力的设备。

4. **共享前端组件**：`frontend/src/components/datasource/BindingOptionSelect.tsx`（指标设计中已规划）改为通用组件，接收 `filter: 'metric' | 'switch'`；开关编辑抽屉直接复用它做「来源 → 设备」选择，属性选择复用同一数据源。

> 结果：两侧各 1 张表、2 套 DTO/API，但共享解析、回退、发现、UI 四层，既不重复造轮子也不牺牲数据模型清晰度。

---

## 3. 控制 API 增量

> 全部沿用统一信封与 camelCase；原 30 条 API + 指标绑定 8 条（31–38）均保持不变。

| # | 方法 | 路径 | 请求体 / 参数 | 响应 `data` | 状态码 |
|---|---|---|---|---|---|
| 39 | GET | `/api/custom-switches` | — | `{items: CustomSwitchDTO[], source: SourceKind, total:int}` | 200 |
| 40 | POST | `/api/custom-switches` | `CustomSwitchCreate` | `CustomSwitchDTO` | 201 / 400 / 409 |
| 41 | PUT | `/api/custom-switches/{id}` | `CustomSwitchUpdate`（部分字段） | `CustomSwitchDTO` | 200 / 404 / 409 |
| 42 | DELETE | `/api/custom-switches/{id}` | — | `{deleted:true}` | 200 / 404 |
| 43 | POST | `/api/custom-switches/reorder` | `{ids: number[]}`（完整顺序） | `{items: CustomSwitchDTO[]}` | 200 / 400 |
| 44 | POST | `/api/custom-switches/{id}/command` | `{command:"ON"\|"OFF"\|"SET_LEVEL", value?: number\|string}`（见 1.4；GAUGE 模式拒绝控制） | `CommandResultDTO`（含 `requestedValue/actualValue/levelLabel/mode`） | 200 / 400 / 404 / 503 |
| 45 | POST | `/api/custom-switches/batch` | `{command, value?, ids?: number[]}`（缺省=全部启用开关，跳过 GAUGE） | `{results:[{id,ok,simulated,message,actualValue}], succeeded, failed}` | 200 / 400 |
| 46 | GET | `/api/custom-switches/catalog` | — | `{categories,icons,commandMapDefaults}`（DB 驱动） | 200 |
| 47 | GET | `/api/custom-switches/options` | — | `BindingOptionsDTO`；**无凭证时返回空 `sources:[]`，绝不列仿真虚拟设备** | 200 |
| 48 | GET | `/api/custom-switches/{id}/energy?days=7` | — | `{points: EnergyPointDTO[]}`（P1，复用耗电链路） | 200 / 404 |
| 55 | GET | `/api/switch-categories` | — | `{items: SwitchCategoryDTO[]}` | 200 |
| 56 | POST | `/api/switch-categories` | `{key,label,iconKeys,defaultControlKind}` | `SwitchCategoryDTO` | 201 / 400 / 409 |
| 57 | DELETE | `/api/switch-categories/{key}` | — | `{deleted:true}`；仍被开关使用或 `is_system=true` 返回 3001 | 200 / 404 / 409 |
| 58 | POST | `/api/custom-switches/import` | `{sourceKind, devices?: string[]}`（缺省=全部已发现真实设备） | `{items: CustomSwitchDTO[], imported, skipped}`；无凭证返回 `imported=0` | 200 |

> 接口 55–57 让「不限于图中这些」落地；接口 58 让用户**在配置真实凭证后**一键把发现的设备导入为自定义开关，导入前列表始终为空。
> 兼容别名：若工程师已按 v1.1 写过 `/api/switches/*`，保留为同一处理函数的别名，前端统一使用 `/api/custom-switches/*`。

**DTO（新增 `backend/app/schemas/custom_switch.py`）**

```python
class CustomSwitchCreate(CamelModel):
    name: str                       # 1–80 字符，trim 后非空
    icon_key: str = "power"
    category: str = "OTHER"          # v1.1：字符串，校验 switch_categories.key
    control_kind: str = "SWITCH"     # SWITCH / LEVEL / GAUGE
    options_json: str | None = None   # LEVEL 必填，JSON 数组
    value_unit: str | None = None
    gauge_metric_key: str | None = None   # GAUGE 优先走指标绑定
    source_kind: SourceKind = SourceKind.SIMULATION
    external_id: str | None = None
    config_ref: str | None = None
    command_map_json: str | None = None
    state_property: str = "state"
    power_property: str = "powerW"
    freshness_threshold_sec: int = 900
    typical_power_w: float = 0.0
    enabled: bool = True
    sort_order: int = 0
    note: str | None = None

class CustomSwitchDTO(CamelModel):
    # 上述全部字段 +
    id: int
    runtime_state: str | None = None   # ON/OFF/UNKNOWN（GAUGE 时为 null）
    current_value: str | float | None = None   # 当前档位/量表读数
    current_value_label: str | None = None     # 「二档」/「5%」/「剩余 108 h」
    online: bool = False
    power_w: float | None = None
    simulated: bool = True             # 来自当前数据源或仿真回退
    age_seconds: int = 0               # 数据新鲜度（v1.1）
    stale: bool = False
    source_label: str | None = None

class BatchCommandDTO(CamelModel):
    command: str                       # ON / OFF / SET_LEVEL
    value: str | float | None = None
    ids: list[int] | None = None
```

**控制语义与兼容**
- `POST /api/custom-switches/{id}/command` 内部把 `command` 经 `command_map_json` 映射为适配器实际命令（默认 `ON→ON`/`OFF→OFF`，兼容现有 `DeviceService.control()` 签名）；解析不到目标设备时**回退仿真**并返回 `simulated=true, ok=true`，绝不向真实设备误发指令。
- `POST /api/devices/{id}/command` 完全保留，供原始设备视图与仪表盘使用；两者共用 `DeviceService.control()`。
- `GET /api/devices` 也保留不变（仪表盘设备状态栏继续用它）。
- 重名 409；非法 category/icon/control_kind、LEVEL 缺 options_json、GAUGE 下发控制 → 1001；目标设备不存在且非仿真 → 503（脱敏原因），但前端可展示「演示模拟」。
- `ageSeconds/stale` 与指标侧同源：由状态和读数的 `ts` 在响应时计算，不入库；前端统一用 `FreshnessLabel.tsx` 展示「19 分钟前」。
- GAUGE 卡片的 `currentValue/currentValueLabel` 若绑定 `gauge_metric_key`，直接复用指标侧的 `FILTER_LIFE_PERCENT` / `FILTER_REMAINING_HOURS`（含维护周期推导），不再单独实现一套寿命计算。
- `POST /api/custom-switches/reorder` 在单事务内重写 sort_order，不逐条提交。
- 路由新增 `backend/app/api/custom-switches.py`，在 `api/router.py` include；`main.py` 不改。

---

## 4. 前端增量

### 4.1 文件清单

| 状态 | 文件 | 职责 / 改动 |
|---|---|---|
| 🆕 | `frontend/src/types/switch.ts` | `CustomSwitch/CustomSwitchCreate/SwitchCategory/SwitchCatalog/BindingOptions` 类型 + 兜底分类常量 |
| 🆕 | `frontend/src/api/custom-switches.ts` | `list/create/update/remove/reorder/command/batch/catalog/options/energy` |
| 🆕 | `frontend/src/components/device/CustomSwitchCard.tsx` | 用户开关卡片：按 `control_kind` 渲染 SWITCH 按钮 / LEVEL 档位下拉 / GAUGE 进度条与倒计时；图标、状态、功率、新鲜度、演示标注、二次确认 |
| 🆕 | `frontend/src/components/device/LevelSelect.tsx` | 档位下拉：从 `options_json` 生成，「二档/三档/自定义档位」，选择后带 value 下发 SET_LEVEL |
| 🆕 | `frontend/src/components/device/CustomSwitchGrid.tsx` | 卡片网格 + 空状态 + 「新增开关」入口 |
| 🆕 | `frontend/src/components/device/CustomSwitchFormDrawer.tsx` | 新增/编辑抽屉（桌面右侧抽屉、移动端底部抽屉），含分类 Chip、图标网格、绑定目标选择 |
| 🆕 | `frontend/src/components/device/SwitchToolbar.tsx` | 全开/全关、排序上移下移、启用筛选 |
| ✏️ | `frontend/src/pages/DevicesPage.tsx` | 主列表改为 `/api/custom-switches`；新增「管理开关」入口；**空列表时显示引导空状态，不回退仿真 DeviceGrid** |
| ✏️ | `frontend/src/pages/DataSourcePage.tsx` | 增加一行说明 + 跳转按钮「插座绑定请到 05 设备控制页」；指标绑定区块说明保持不变 |
| ♻️ | `frontend/src/components/datasource/BindingOptionSelect.tsx`（指标设计新增） | 改为通用 `filter='metric'\|'switch'`，供开关抽屉复用 |
| ✏️ | `frontend/src/components/common/ConfirmDialog.tsx` | 仅需支持更长描述文案（无需结构改动） |
| ✏️ | `frontend/src/types/device.ts` | 不变；原始设备类型继续服务于仪表盘与回退视图 |

### 4.2 交互设计

> 下图为**配置真实凭证并导入设备之后**的呈现；无凭证时页面只有引导空状态，不显示任何卡片。

```
05 / 设备控制      [当前源：米家云端] [全开] [全关] [＋ 新增开关] [刷新]
┌────────────┬────────────┬────────────┬────────────┐
│ 💡 鱼缸灯   │ 🔥 加温棒   │ 🫧 氧气泵   │ ❄ 风扇     │
│ 鱼缸内·灯    │ 鱼缸内·加热  │ 鱼缸内·增氧  │ 鱼缸内·散热  │
│ 运行中 8.6W │ 运行中 38W  │ 已关闭      │ 未知       │
│ [打开][关闭] │ [打开][关闭] │ [打开][关闭] │ [打开][关闭] │
│ 米家云端·实时│ 米家云端·实时│ 局域网·实时  │ 19 分钟前   │
│ [编辑][↑][↓] │ …          │ …          │ …          │
├────────────┼────────────┼────────────┼────────────┤
│ 💧 水泵 [二档 ▾] │ 🔥 加热棒      │ 🧪 滤芯寿命    │ ⏱ 剩余时间    │
│ 运行中·二档   │ 已关闭      │ ███░░ 5%   │ 108 h      │
└────────────┴────────────┴────────────┴────────────┘
```
- 卡片按 `control_kind` 渲染：SWITCH 两个按钮；LEVEL 一个 `LevelSelect` 下拉（档位来自 `options_json`，如「二档」），切换即下发 `SET_LEVEL + value` 并二次确认；GAUGE **无按钮**，显示进度条/倒计时/数字（复用指标侧 `MetricGauge`），可显示「滤芯寿命 5%」「剩余 108 h」。
- 新增/编辑抽屉：名称 → 分类 Chip（来自 catalog 表，可新增自定义分类）→ 图标网格 → 绑定目标（复用 `BindingOptionSelect`：来源/设备）→ **控制模式与档位列表（LEVEL 时填写）** → 状态/功率属性与命令映射（高级，折叠）→ 典型功率/备注 → 启用 → 保存。
- 二次确认保持：真实源显示「即将向米家云端下发开启指令」；档位模式显示「切换到二档」；仿真显示「仅模拟执行，不下发真实设备」。
- 失败反馈走现有 toast；失败后自动 refetch 状态，不乐观更新为真；档位回读失败时 `actualValue=null`，只显示「指令已下发，回读待确认」，不谎报档位。
- 数据新鲜度：卡片底部用共享 `FreshnessLabel` 显示「19 分钟前」「刚刚」；`stale=true` 用弱文色 + 小圆点，不用闪烁或危险色。
- 状态回读：`runtime_state` 为 UNKNOWN 时**不显示 OFF**，显示「未知」，避免误导；`current_value` 为 NULL 时空档位，不用旧值、不填仿真值。
- **无凭证空状态**：`/api/custom-switches` 返回空数组时，页面显示「未配置数据源 / 前往设置」引导（按钮跳 06 数据源设置页），**不展示任何仿真开关卡片**，也不回退原 DeviceGrid；若用户手动指定 SIMULATION 模式且无凭证，仍按空列表处理。
- **示例图仅作数据类型清单，UI 不照搬**：保持深色墨底、衬线标题、细线分隔、暖金强调 ≤5%、1px 边框、无渐变发光。
- 移动端（<768px）：卡片单列；抽屉 `anchor="bottom"` 全宽；档位下拉原生 select 风格；排序用上移/下移按钮而非拖拽（免引第三方库）；全开/全关按钮全宽；网格 gap 保持 16–18px。

### 4.3 「绑定插座」放在哪里：建议

**放在设备控制页的开关编辑抽屉里**，理由：
1. 用户心智是「给这个开关接一个插座」，与命名/图标/分类同屏完成最自然；
2. 数据源设置页已有凭证 + 四个数据源状态 + 指标绑定区块，再塞插座绑定会过长，且破坏 06 页的信息层级；
3. 设备页已有 `DeviceGrid` 与实时设备状态，绑定目标下拉数据就在手边。

数据源设置页只做**一处轻量引导**（一行文案 + 按钮跳转 05），不做二次表单。指标绑定仍留在 06 页，两者通过共享组件保持视觉一致。

---

## 5. 种子数据与迁移

### 5.1 种子策略（v1.2：**无凭证零开关**，删除全部仿真占位）

- **删除** v1.0/v1.1 中「预置 4/7 个仿真占位开关」方案：`switch_seed` 不再写任何 `custom_switches` 行；`sim-*` 虚拟设备不再作为可绑定目标出现在任何选项接口。
- 首次启动/新账户：`custom_switches` 表为空，设备页显示引导空状态；`switch_categories` 仍种子 10 个系统分类（分类是配置目录，不是设备占位）。
- 配置真实凭证后：用户可点「从已发现设备导入」（接口 58）手动创建开关，或在「新增开关」抽屉里选择真实设备绑定；系统**绝不自动创建仿真开关**。
- 模板（可选）：`backend/app/switches/templates.json` 保存「鱼缸插座/鱼缸灯/水泵二档/滤芯寿命」等**表单预填模板**（名称、类别、推荐图标、options_json 示例），仅在用户主动点「使用模板」时填表单，不落库、不展示为设备卡。
- 旧库兼容：若历史库存在 `source_kind='SIMULATION'` 的开关行，启动时**不删除数据**（避免破坏用户记录），但 API 列表默认过滤 `enabled=1 AND source_kind != 'SIMULATION'`；用户可在设备页手动启用/删除。若无凭证，即使启用也不显示占位卡。
- `simulation.py` **不再新增** sim-aerator/sim-fan/sim-socket/sim-pump 设备；原 sim-heater/sim-filter/sim-light 仅保留供指标侧仿真历史序列与旧 `/api/devices` 回归，不出现在绑定选项。

### 5.2 已有数据库兼容

- `custom_switches` 是新表，由 `create_all()` 自动建表，**无需 ALTER TABLE**。
- 新增独立 setting key `custom_switch_seed_version="2"`（v1.2 升级标记，仅用于幂等标记，不写开关行）；`switch_categories` 由 `switch_category_seed_version="1"` 幂等种子（系统分类 `is_system=1` 不覆盖用户改动），**不改动 `seed_version` / `metric_binding_seed_version` / `metric_definition_seed_version`**。
- 与指标绑定增量的迁移注意点：`METRIC_BINDING_DESIGN.md` 中要求对 `readings` 做 `PRAGMA + ALTER TABLE` 加列；本增量**不引入任何新列到既有表**，两项可独立上线。两处对 `simulation.py` 的修改（新指标配置 + 新仿真设备）建议由工程师**合并为一次编辑**，避免冲突。
- 旧库原有的 `sim-heater`/`sim-light` 记录与 `readings` 数据不受影响；新开关只是复用相同 external_id。

---

## 6. 增量任务分解（面向正在实现中的工程师）

> 前提：`METRIC_BINDING_DESIGN.md` 的 I01（共享 BindingTarget / resolver / discovery 骨架）先落地或同步落地；v1.1 起 GAUGE 卡依赖指标侧 I05（寿命指标），建议两项同步推进。以下 4 个任务按依赖排序，均只改必要文件。

### S01 · 自定义开关数据层与控制 API（P0）

- **新增**：`backend/app/models/custom_switch.py`、`backend/app/models/switch_category.py`、`backend/app/repositories/custom_switch_repo.py`、`backend/app/schemas/custom_switch.py`、`backend/app/schemas/switch_category.py`、`backend/app/services/custom_switch_service.py`、`backend/app/services/switch_seed.py`、`backend/app/api/custom-switches.py`、`backend/app/api/switch_categories.py`、`backend/app/switches/__init__.py`、`backend/app/switches/catalog.py`、`backend/app/bindings/{__init__,target,resolver,discovery}.py`
- **修改**：`backend/app/datasources/base.py`（CommandResult 增 4 字段 + `control_device(..., value=None)`；只增不改）、`cloud.py`、`lan.py`（档位下发/回读）；各 `__init__.py`；`api/router.py`；`db/init_db.py`（仅种子分类，**不写开关行**）；`services/device_service.py`（抽 `_resolve_external_id`，签名不变）
- **验收**：新/旧库启动正常，开关表为空、系统分类 10 条存在；14 条新 API 可用且信封/camelCase 正确；无凭证时 options 返回空；LEVEL 下发 `SET_LEVEL+2` 返回 `levelLabel='二档'`；GAUGE 拒绝控制返回 1001；重名 409；旧 command 接口回归通过。

### S02 · 前端自定义开关界面（P0）

- **新增**：`frontend/src/types/switch.ts`、`frontend/src/api/custom-switches.ts`、`frontend/src/components/device/{CustomSwitchCard,CustomSwitchGrid,CustomSwitchFormDrawer,SwitchToolbar,LevelSelect}.tsx`、`frontend/src/components/datasource/SwitchCategoryEditor.tsx`
- **修改**：`frontend/src/pages/DevicesPage.tsx`（主列表换开关，空列表回退 DeviceGrid）、`frontend/src/pages/DataSourcePage.tsx`（加跳转引导）、`frontend/src/components/datasource/BindingOptionSelect.tsx`（改通用）、`frontend/src/components/common/FreshnessLabel.tsx`（指标侧新增，复用）、`MetricGauge.tsx`（GAUGE 卡复用，指标侧新增）
- **验收**：完成「新增开关 → 选仿真插座 → 开关 → 水泵切二档 → 编辑 → 排序 → 删除」闭环；滤芯寿命显示 5% 进度条与「剩余 108 h」；温湿度显示「19 分钟前」；移动端底部抽屉可用；仿真标注「演示」；三档断点无溢出且不照搬示例图样式。

### S03 · 联调、测试与文档（P0）

- **新增**：`backend/tests/test_custom_switches.py`（CRUD/重名409/排序/批量/开关/档位/GAUGE拒绝/新鲜度/状态回读/缺凭证回退）
- **修改**：`docs/API.md`（追加 39–48、55–57）、`docs/ARCHITECTURE.md`（加一行指向本文档）、`README.md`（自定义开关用法）、两份增量设计互引
- **验收**：pytest 全绿 + `npm run build` 零错误；空 `.env` 全新启动设备页显示「未配置数据源 / 前往设置」且**无任何仿真开关卡**；配置 LAN 凭证并导入真实设备后 SWITCH/LEVEL/GAUGE 均可操作，状态与功率回读为 REAL；Docker/CI 不受影响。

### S04 · 配置驱动设备类型与图元（P1，依赖 S01；可与 S02 并行）

- **新增**：`backend/app/api/switch_categories.py`（若 S01 未包含可移入本任务）、`frontend/src/components/datasource/SwitchCategoryEditor.tsx`
- **修改**：`backend/app/switches/catalog.py`（改表驱动 + 缓存失效）、`frontend/src/pages/DevicesPage.tsx`（表单读取动态分类）
- **验收**：用户新增 `CUSTOM_*` 分类与图标 key 后，设备页表单立即出现该选项；未识别 icon 回退通用图标不报错；系统分类不可删除。

### 依赖图

```mermaid
graph LR
    I01["指标增量 I01<br/>共享 BindingTarget/Resolver"] --> S01["S01 开关数据层与 API"]
    I05["指标增量 I05<br/>寿命指标/新鲜度/配置定义"] --> S01
    I05 --> S02
    S01 --> S02["S02 开关前端界面"]
    S01 --> S03["S03 联调测试文档"]
    S01 --> S04["S04 配置驱动设备类型"]
    S02 --> S03
    S04 --> S03
```

> 并行提示：S02 可在 S01 的 API 契约确定后开工；S01 与指标增量的 I02 可并行；GAUGE 卡依赖 I05 的寿命指标，若 I05 延后，S02 可先完成 SWITCH/LEVEL 并把 GAUGE 留到最后。

---

## 7. 待明确事项

| # | 事项 | 当前处理 | 需确认 |
|---|---|---|---|
| S1 | 米家插座是否支持状态回读属性（`on`/`power`/`state`） | 用 `state_property` 可配置，默认 `state`；读不到显示 UNKNOWN 不猜 | 用户提供插座型号后联调 |
| S2 | 一个插座控制多个开关（如插排） | v1 允许多个 custom_switches 指向同一 external_id，但会提示「同一插座已绑定 N 个开关」 | 用户 |
| S3 | 多值控制能力 | **已确定并实现，不再是待确认项**：`control_kind` 三态 SWITCH/LEVEL/GAUGE，水泵二档用 `SET_LEVEL + value`，档位由 `options_json` 定义；布尔向后兼容。仅连续调光/TOGGLE 不在 v1 范围 | 无（用户已通过图示明确） |
| S4 | 全开/全关的执行顺序与失败策略 | 按 sort_order 顺序逐个执行，失败不回滚、汇总 succeeded/failed | 用户 |
| S5 | 开关操作是否需要审计日志 | v1 只在 toast 反馈，不落库；P2 可加 `switch_logs` | 用户 |
| S6 | 自定义图标是否允许上传 | v1.1 允许填任意 MUI Icons key（前端找不到回退通用图标），**不支持上传图片**，避免资源管理与安全审查 | 用户 |
| S7 | 档位设备真实属性名 | 默认读 `level`；可由 `power_property` 覆盖；米家型号确认后联调 | 用户提供水泵型号 |
| S8 | GAUGE 卡是否可绑定非寿命指标 | 可绑定任意语义指标 key（功率/温度/湿度），由 `gauge_metric_key` 配置 | 用户 |

---

**文档结束** · 架构师：高见远（Gao）· 与 `docs/METRIC_BINDING_DESIGN.md` 共同构成完整增量设计；冲突处以各自文档的增量条款为准。
