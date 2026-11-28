# 领域模型与类型化事件设计（DOMAIN MODEL DESIGN v1.0）

> 架构师：高见远（Gao）· 用户原话：「我觉得应该用面向对象的思路，或者说模块化的思路，如什么时候加了什么鱼，多少条，多大；什么时候加了多少水，什么水等等」
> 性质：领域建模层面的重构增量；落盘本文档，与 `ARCHITECTURE.md`、`METRIC_BINDING_DESIGN.md`、`DEVICE_SWITCH_DESIGN.md`、`MULTIUSER_DESIGN.md`、`INSIGHT_FEATURES_DESIGN.md` 互引。
> 不变约束：多账户 `owner_id=user_id` 隔离、SQLite、API 信封 `{code,data,message}`、camelCase、仿真不伪装真实、深色编辑风 + 移动端、Docker/CI 不变。

---

## 0. 问题诊断（为什么必须改）

现有 `backend/app/models/maintenance.py` 的 `MaintenanceLog` 用 `event_type + metadata_json` 承载所有一次性事件，这是**反模式**：

| 问题 | 具体表现 |
|---|---|
| 无 schema | 「鱼多大 / 多少条 / 什么品种」「水多少升 / 什么水 / 是否除氯 / 加了多少」全塞进一个无约束 JSON |
| 无法类型化校验 | 数量可以是 0 或负数、体长可以是字符串、换水量可以缺失，数据库层完全拦不住 |
| 无法查询/聚合 | 「上月加了多少升水」「这批鱼平均体长」「按水类型统计换水次数」只能全表拉出来在应用层解析 JSON |
| 前端只能猜字段 | 表单靠约定 key，无法从后端生成强类型字段，移动端数字键盘/单位后缀也无从配置 |
| 领域语义丢失 | 「加鱼」既是维护任务打卡，又是生物档案变更，还可能是支出记录，单一 JSON 无法表达 |

**结论**：把「周期任务的打卡留痕」与「一次性领域事件」分离。`maintenance_logs` 只保留周期任务的执行记录；加鱼、换水、喂食、用药等进入**类型化事件表**，每类事件有自己的字段、约束、索引与 DTO。

> 该结论**覆盖** `INSIGHT_FEATURES_DESIGN.md` X03 中「用 `maintenance_logs.metadata_json` 存加鱼/换水载荷」的写法；X03 的快捷记录改走本文档的类型化事件 API，`maintenance_logs` 不再写入新 `metadata_json`（旧数据只读迁移）。

---

## 1. 领域模块划分（Bounded Contexts）

### 1.1 模块清单与边界

| Context | 职责边界 | 聚合根 | 实体 | 值对象 | 领域服务 | 仓储接口 | 对外应用服务 | 依赖 |
|---|---|---|---|---|---|---|---|---|
| **identity** | 账户、认证、会话、凭证归属 | `User` | `UserCredential` | `Email`、`PasswordHash` | `AuthService` | `UserRepo`、`CredentialRepo` | `AuthAppService` | 无 |
| **aquarium** | 鱼缸本体：容积、建缸日、目标水质带 | `Tank` | — | `Volume`、`TargetBand`、`WaterType` | `TankService` | `TankRepo` | `TankAppService` | identity |
| **monitoring** | 指标定义、绑定、读数、新鲜度 | `MetricDefinition`（配置）/ `Reading`（时序） | `MetricGroup`、`MetricBinding` | `MetricKey`、`Unit`、`Quality` | `MetricRegistry`、`ReadingService` | `ReadingRepo`、`MetricBindingRepo`、`MetricDefinitionRepo` | `ReadingAppService`、`MetricAppService` | identity、aquarium（目标带） |
| **livestock** | 生物档案与生命周期事件 | `Creature` | `LivestockEvent` | `Species`、`BodyLength`、`CreatureCategory` | `LivestockEventService`、`CreatureService` | `CreatureRepo`、`LivestockEventRepo` | `LivestockAppService` | identity、aquarium |
| **water** | 换水/加水事件与水质快照 | `WaterChangeEvent` | — | `WaterType`、`Volume`、`Additive` | `WaterChangeService` | `WaterChangeRepo` | `WaterAppService` | identity、aquarium |
| **equipment** | 设备发现、自定义开关、控制 | `CustomSwitch` | `Device`、`SwitchCategory` | `ControlKind`、`LevelOption` | `DeviceControlService` | `CustomSwitchRepo`、`DeviceRepo` | `EquipmentAppService` | identity、monitoring（功率指标，只读） |
| **maintenance** | 周期任务、打卡、到期提醒 | `MaintenanceTask` | `MaintenanceLog` | `Interval`、`DueDate` | `MaintenanceService` | `MaintenanceRepo` | `MaintenanceAppService` | identity、aquarium；打卡时**调用** livestock/water 应用服务 |
| **insights** | 健康分、周报、异常检测、统一时间线 | —（只读投影） | — | `Score`、`AnomalyRule` | `HealthScoreService`、`AnomalyDetector`、`WeeklyReportService`、`TimelineService` | 只读各域仓储/查询接口 | `InsightAppService` | monitoring、livestock、water、maintenance、equipment |

### 1.2 依赖方向（禁止循环）

```mermaid
graph TD
    ID[identity] --> AQ[aquarium]
    ID --> MO[monitoring]
    AQ --> MO
    ID --> LS[livestock]
    AQ --> LS
    ID --> WA[water]
    AQ --> WA
    ID --> EQ[equipment]
    MO --> EQ
    ID --> MT[maintenance]
    AQ --> MT
    MT -->|打卡触发命令| LS
    MT -->|打卡触发命令| WA
    MO --> IN[insights]
    LS --> IN
    WA --> IN
    MT --> IN
    EQ --> IN
```

**规则**：
1. 上层可依赖下层，**禁止反向**（如 monitoring 不得 import livestock）。
2. 跨域只允许通过**应用服务接口**或**领域事件**（同步进程内事件总线）；禁止直接 import 对方的 Repository。
3. `insights` 只能读，不得写任何业务表。
4. `maintenance → livestock/water` 是唯一允许的“写跨域”，通过应用服务命令（不是直接建对方实体）。

### 1.3 上下文映射（Context Map）

| 上游 → 下游 | 模式 | 说明 |
|---|---|---|
| identity → 全部 | Shared Kernel | `owner_id`/`User` 是所有查询的隔离边界 |
| monitoring → insights | Customer/Supplier | 健康分/周报读取指标与新鲜度 |
| livestock → insights | Customer/Supplier | 生物统计、体长分布 |
| water → insights | Customer/Supplier | 换水频次/总量 |
| maintenance → livestock/water | Domain Event / Command | 打卡「加鱼」发布 `FishAdded`，livestock 更新档案并写事件 |
| equipment → insights | Conformist | 只读功率/在线状态 |

---

## 2. 包结构取舍（必须给结论）

### 2.1 两个方案

**方案 A：按域内聚的垂直包**
```
backend/app/modules/livestock/{models,repositories,services,schemas,api}.py
backend/app/modules/water/{...}
```
- 优点：边界最清晰，删除/替换一个域只动一个目录。
- 缺点：现有 240+ 文件（models/repositories/services/api/schemas 已按层建好）需要整体搬迁；所有 import 路径、测试、Alembic/建表顺序都要改；一次性返工风险极高，且当前功能仍在增量交付。

**方案 B：保留分层，内部按域分组（推荐）**
```
backend/app/models/livestock.py          # Creature + LivestockEvent
backend/app/models/water.py              # WaterChangeEvent
backend/app/models/tank.py
backend/app/repositories/livestock_event_repo.py
backend/app/services/livestock_service.py
backend/app/schemas/livestock_event.py
backend/app/api/livestock.py
backend/app/domain/livestock/events.py   # 纯领域对象/命令，不含 ORM
backend/app/domain/water/events.py
```
- 优点：零文件搬迁、零 import 破坏；按文件名前缀即可看出所属域；可增量迁移；与现有测试兼容。
- 缺点：边界靠规范与 review 保证，不如垂直包“物理强制”。

### 2.2 结论

**采用方案 B（分层内按域分组 + 轻量 `domain/` 纯对象层）**，理由：
1. 最小破坏：现有 240+ 文件与已通过测试全部保留；
2. 可增量：新功能直接按域命名新增，旧文件在触碰时再逐步归位；
3. 仍满足用户“模块化/面向对象”：领域对象、值对象、领域事件放 `app/domain/<context>/`，ORM 只做持久化，应用服务只编排；
4. 引入 `import-linter`（可选，CI 增量）约束 `domain` 不依赖 `models/services/api`、跨域不得 import 对方 Repository，弥补物理隔离不足。

> v2 若域稳定，再按方案 A 机械搬迁；不建议现在做。

### 2.3 依赖规则（写入 code review checklist）

```
api → services → repositories → models
services → domain（纯对象/事件）
domain → 仅标准库 + app.utils（不得 import models/repositories/services/api）
跨域：只 import 对方 app/services/<ctx>_service.py 的公开应用服务，禁止 import 对方 repositories
```

---

## 3. 类型化领域事件（核心）

### 3.1 通用约定

- 每张事件表都有：`id`、`owner_id`（=user_id，NOT NULL）、`tank_id`（NOT NULL，默认缸）、`event_at`/`event_date`、`note`、`client_request_id`（幂等键）、`maintenance_log_id`（NULL，软引用，来源于哪次周期打卡）、`created_at`。
- `client_request_id` 唯一约束 `(owner_id, client_request_id)`，前端生成 UUID；重复提交返回已存在记录（200）而非重复插入。
- 时间：`event_at` 为 ISO8601 UTC（TEXT），`event_date` 为 `YYYY-MM-DD`（Asia/Shanghai 自然日）；body length 等数值用 REAL。
- 金额用 `NUMERIC(10,2)`，单位元。

### 3.2 `LivestockEvent`（加鱼/减鱼/死亡/转移/生病/康复）

**表 `livestock_events`（新增 `backend/app/models/livestock.py`）**

| 字段 | 类型 | 约束 |
|---|---|---|
| id | INTEGER | PK |
| owner_id | INTEGER | NOT NULL，索引 |
| tank_id | INTEGER | NOT NULL，FK→tanks.id（RESTRICT） |
| creature_id | INTEGER | NULL，软引用 creatures.id（不设 FK，档案删除不丢历史） |
| event_type | VARCHAR(16) | NOT NULL；`ADD`/`REMOVE`/`DEATH`/`TRANSFER`/`SICK`/`RECOVER` |
| species_name | VARCHAR(80) | NOT NULL |
| category | VARCHAR(16) | NOT NULL；FISH/PLANT/SHRIMP/SNAIL/OTHER |
| count | INTEGER | NOT NULL，`CHECK(count > 0)` |
| size_cm | REAL | NULL，`CHECK(size_cm IS NULL OR size_cm > 0)`，单尾体长 |
| unit_price | NUMERIC(10,2) | NULL，`CHECK(unit_price IS NULL OR unit_price >= 0)` |
| event_date | TEXT(10) | NOT NULL |
| event_at | TEXT(32) | NOT NULL |
| reason | VARCHAR(80) | NULL（死亡原因/转移去向/生病症状） |
| note | TEXT | NULL |
| client_request_id | VARCHAR(64) | NOT NULL |
| maintenance_log_id | INTEGER | NULL |
| created_at | TEXT(32) | NOT NULL |

索引：`(owner_id, event_date DESC)`、`(owner_id, species_name)`、`(owner_id, event_type)`；唯一 `(owner_id, client_request_id)`。

**领域约束**：
- `ADD` 时 `creature_id` 可空，服务在同事务内 upsert `Creature`（同名+同 category+ACTIVE 则累加 count，否则新建），并把 `creature_id` 回填。
- `DEATH`/`REMOVE`/`TRANSFER` 时按 `creature_id` 或 `species_name` 减少 `Creature.count`（不低于 0），并写 `status=DEAD/REMOVED` 视规则；`count` 不得超过当前档案数量（否则 409）。
- `SICK`/`RECOVER` 只更新 `Creature.status`（SICK/ACTIVE），不改变数量。
- `size_cm` 是**单尾平均体长**，用于「这批鱼平均体长」聚合；不做逐尾记录（P2 可拆 `livestock_individuals`）。

### 3.3 `WaterChangeEvent`（换水/加水）

**表 `water_change_events`（新增 `backend/app/models/water.py`）**

| 字段 | 类型 | 约束 |
|---|---|---|
| id | INTEGER | PK |
| owner_id | INTEGER | NOT NULL |
| tank_id | INTEGER | NOT NULL FK→tanks.id |
| event_type | VARCHAR(16) | NOT NULL；`CHANGE`（换水）/`TOP_UP`（加水） |
| volume_l | REAL | NOT NULL，`CHECK(volume_l > 0 AND volume_l <= 2000)` |
| water_type | VARCHAR(16) | NOT NULL；`TAP`/`RO`/`MINERAL`/`AGED`/`DEIONIZED`/`OTHER` |
| water_temp_c | REAL | NULL，`CHECK(0 <= water_temp_c <= 45)` |
| dechlorinated | BOOLEAN | NOT NULL DEFAULT 0 |
| dechlorinator_product | VARCHAR(80) | NULL（除氯剂品牌/型号） |
| additives_json | TEXT | NULL，结构化数组 `[{name,dose,unit}]` |
| ph_before / ph_after | REAL | NULL，`CHECK(0 <= ph <= 14)` |
| tds_before / tds_after | REAL | NULL，`CHECK(tds >= 0)` |
| event_at | TEXT(32) | NOT NULL |
| note | TEXT | NULL |
| client_request_id | VARCHAR(64) | NOT NULL |
| maintenance_log_id | INTEGER | NULL |
| created_at | TEXT(32) | NOT NULL |

索引：`(owner_id, event_at DESC)`、`(owner_id, water_type)`；唯一 `(owner_id, client_request_id)`。

**为什么 `additives_json` 允许 JSON**：添加剂是「名称+剂量+单位」的**同质小数组**，种类随用户自由扩展，单独建表会为每次换水增加 1:N 关联与联表成本，且不需要跨事件按添加剂聚合（若将来需要，再抽 `additives` 字典表）。**边界**：JSON 只允许该固定三字段数组，服务层用 Pydantic 校验，拒绝任意嵌套；其余换水字段全部列化。

**领域约束**：
- `volume_l / tank.total_volume_l = change_ratio`，响应 DTO 计算返回，不落库。
- `volume_l > tank.total_volume_l * 2` → 409 `3002`，需 `confirmLargeVolume=true` 才能保存。
- `water_type=TAP` 且 `dechlorinated=false` → 返回 `warning` 字段（不阻止保存），前端黄条提示。
- `ph_after/tds_after` 可自动生成一条 MANUAL `Reading`（可选 `writeReadings=true`，默认 false，避免重复录入）。

### 3.4 P1 预留：`FeedingEvent` / `MedicationEvent` 字段草案

**FeedingEvent**：`food_type`（FROZEN/DRY/LIVE/GEL/OTHER）、`food_name`、`amount_g`、`feed_count`、`event_at`、`note`、`livestock_event_id?`（关联某批鱼）。
**MedicationEvent**：`product`、`active_ingredient`、`dose`、`dose_unit`（ml/g/tablet）、`duration_days`、`target_species`、`event_at`、`note`。
v1 只建表结构文档与 API 预留（84/85），不要求前端实现。

### 3.5 与 `maintenance_logs` 的关系

| 场景 | 归属 |
|---|---|
| 周期任务（洗棉、换滤材、每周换水）到点打卡 | `maintenance_logs`（保留；`event_type`/`metadata_json` 字段**冻结为只读**，不再写新值） |
| 一次性「今天换了 20L 水」 | `water_change_events` |
| 一次性「加了 6 条宝莲灯，2.5cm」 | `livestock_events` |
| 周期换水任务打卡时同时记录水量 | `maintenance_logs` 记打卡 + 同事务写 `water_change_events`，事件 `maintenance_log_id` 指回日志 |

`maintenance_logs.metadata_json` 仅用于**历史数据迁移读取**，API 不再写入；迁移完成后可保留列（SQLite 删列风险大）但标记 deprecated。

---

## 4. Tank 聚合

**表 `tanks`（新增 `backend/app/models/tank.py`）**

| 字段 | 类型 | 说明 |
|---|---|---|
| id / owner_id | INTEGER | owner 隔离 |
| name | VARCHAR(80) | 如「主缸」「繁殖缸」；唯一 `(owner_id,name)` |
| total_volume_l | REAL | NOT NULL，`CHECK(>0)`，默认 60（可由 `DEFAULT_TANK_VOLUME_L` 配置） |
| setup_on | TEXT(10) | 建缸日 |
| target_temp_min / max | REAL | 默认 23/24 |
| target_ph_min / max | REAL | 默认 6.0/6.8 |
| target_tds_min / max | REAL | 默认 20/60 |
| is_default | BOOLEAN | 每 owner 仅一个默认，服务层事务保证 |
| created_at / updated_at | TEXT(32) | — |

- 换水比例 = `volume_l / tank.total_volume_l`（DTO 计算）。
- **多缸归属**：事件、creatures 均带 `tank_id`；当前 readings 是 owner 级时序，暂不加 tank_id（避免大迁移），P2 再按 tank 拆分。**v1 默认每账户一个「主缸」**。
- 迁移：为每个 owner 创建默认 Tank（`total_volume_l` 取 `DEFAULT_TANK_VOLUME_L`，默认 60；`setup_on` 取该 owner 最早 creature 的 `added_on` 或今天）；所有事件写 `tank_id=默认缸`；`creatures` 增 `tank_id` 可空列（P1 再回填）。
- 删除缸：仍有事件/生物时返回 409 `3001`，需先迁移。

---

## 5. 统一时间线

### 5.1 取舍：应用层归并（推荐）

| 方案 | 优点 | 缺点 |
|---|---|---|
| SQL `UNION ALL` | 单次查询、天然分页 | 各表字段差异大，需 padding 成统一列；SQLite 对 UNION 排序+分页可读性差；新增事件类型要改 SQL |
| **应用层归并（选定）** | 每域 DTO 独立、易扩展、易加中文 label | 需按类型分别查询再归并；分页要处理“每类取多少” |

**实现**：`TimelineService.query(types, from, to, cursor, limit)`：
1. 对每个启用类型查询 `occurredAt < cursor` 的最新 `limit` 条（各自索引命中）；
2. 归并排序（`occurredAt DESC, id DESC`），截取 `limit`；
3. 返回 `nextCursor = 最后一条的 (occurredAt, type, id)` 的 base64；
4. 时间线只读，不写库。

### 5.2 DTO

```python
class TimelineItemDTO(CamelModel):
    id: str                  # "livestock:12" / "water:8" / "maintenance:33" / "reading:120"
    type: str                # LIVESTOCK / WATER_CHANGE / MAINTENANCE / READING
    type_label: str          # 加鱼 / 换水 / 维护打卡 / 水质记录
    occurred_at: str
    title: str               # "加了 6 条宝莲灯"
    summary: str             # "2.5cm · 18.0 元/尾"
    details: dict            # 类型化字段，前端按 type 渲染
    source_quality: str | None  # MANUAL/REAL/SIMULATED/DERIVED，仿真不伪装
    legacy: bool = False
```

### 5.3 API

| # | 方法 | 路径 | 参数 | 响应 |
|---|---|---|---|---|
| 83 | GET | `/api/timeline` | `from?`, `to?`, `types?=livestock,water,maintenance,reading`, `cursor?`, `limit=30` | `{items: TimelineItemDTO[], nextCursor}` |

---

## 6. API 增量（编号 71 起）

| # | 方法 | 路径 | 请求体 | 响应 `data` | 状态码 |
|---|---|---|---|---|---|
| 71 | GET | `/api/tanks` | — | `{items: TankDTO[]}` | 200 |
| 72 | POST | `/api/tanks` | `TankCreate` | `TankDTO` | 201 / 400 / 409 |
| 73 | PUT | `/api/tanks/{id}` | `TankUpdate` | `TankDTO` | 200 / 404 |
| 74 | DELETE | `/api/tanks/{id}` | — | `{deleted:true}`；有事件时 409 | 200 / 404 / 409 |
| 75 | GET | `/api/livestock-events` | `type?`, `species?`, `from?`, `to?`, `limit=50`, `cursor?` | `{items, nextCursor, stats:{totalAdded, avgSizeCm}}` | 200 |
| 76 | POST | `/api/livestock-events` | `LivestockEventCreate` | `LivestockEventDTO` | 201 / 400 / 404 / 409 |
| 77 | PUT | `/api/livestock-events/{id}` | `LivestockEventUpdate` | `LivestockEventDTO` | 200 / 404 |
| 78 | DELETE | `/api/livestock-events/{id}` | — | `{deleted:true}`（不回滚已变更的档案，需显式修正） | 200 / 404 |
| 79 | GET | `/api/water-changes` | `type?`, `from?`, `to?`, `limit=50`, `cursor?` | `{items, nextCursor, stats:{totalVolumeL, changeCount}}` | 200 |
| 80 | POST | `/api/water-changes` | `WaterChangeCreate`（含 `confirmLargeVolume?`） | `WaterChangeDTO` | 201 / 400 / 409 |
| 81 | PUT | `/api/water-changes/{id}` | `WaterChangeUpdate` | `WaterChangeDTO` | 200 / 404 |
| 82 | DELETE | `/api/water-changes/{id}` | — | `{deleted:true}` | 200 / 404 |
| 83 | GET | `/api/timeline` | 见 5.3 | `{items, nextCursor}` | 200 |
| 84 | GET/POST | `/api/feeding-events` | P1 | P1 | 200/201 |
| 85 | GET/POST | `/api/medication-events` | P1 | P1 | 200/201 |
| 86 | GET | `/api/livestock-events/stats` | `from?`, `to?` | `{bySpecies:[{species,count,avgSizeCm}], totalAdded, totalRemoved}` | 200 |

**校验与幂等**
- 所有 POST 必须带 `clientRequestId`（UUID）；重复键返回 200 + 已存在 DTO（不重复写）。
- `count>0`、`sizeCm>0|null`、`volumeL>0`；pH 0–14、温度 0–45、TDS ≥0。
- `volumeL > tank.totalVolumeL*2` → 409 `3002`，提示「换水量超过缸容 2 倍，请确认」；带 `confirmLargeVolume=true` 放行。
- 跨账户/跨缸访问一律 404（不泄露存在性）。
- 事件创建/修改后发布进程内领域事件（`FishAdded`、`WaterChanged`），供 insights 缓存失效/健康分重算；失败不影响主事务提交（best-effort）。

---

## 7. 迁移：`metadata_json` 旧数据解析

### 7.1 解析规则

| 旧 event_type | 目标表 | 字段映射（含别名） |
|---|---|---|
| `ADD_FISH` / `ADD` | `livestock_events` | `species_name`←`name/species/species_name/fish`；`count`←`count/qty/quantity/num`；`size_cm`←`size/size_cm/length`；`unit_price`←`price/unit_price`；`event_date`←`done_on/date/added_on`；`reason`←`reason`；`note`←`note` |
| `WATER_CHANGE` / `CHANGE_WATER` | `water_change_events` | `volume_l`←`volume/volume_l/liters/l`；`water_type`←`water_type/type`（中文映射：自来水→TAP、纯水/RO→RO、矿泉水→MINERAL、困水→AGED、去离子→DEIONIZED）；`water_temp_c`←`temp/water_temp`；`dechlorinated`←`dechlorinated/chlorine_removed`；`ph_before/after`、`tds_before/after`；`event_at`←`done_at` |

`event_type=ADD_PLANT` 也进 `livestock_events`（category=PLANT）。

### 7.2 执行策略

1. 启动时若 `event_migration_version < 1`，**先备份** `data/smart_aquarium.db` 为 `backup_pre_domain_<ts>.db`；
2. 按 owner 扫描 `maintenance_logs.metadata_json IS NOT NULL` 且 `event_type IN (...)` 的行；
3. 能解析且通过校验 → 插入目标事件表，`maintenance_log_id` 指回日志，`client_request_id = f"legacy-{log.id}"`（天然幂等）；
4. 解析失败（缺关键字段/类型不符/超范围）→ **保留原日志不动**，写入 `metadata_json` 的 `legacy` 标记（`{"legacy":true,"migrationError":"missing volume_l"}`），并把计数写入 setting `legacy_event_unmigrated_count`；
5. 成功后设置 `event_migration_version=1`；重复启动不重复迁移；
6. 时间线对未迁移的 legacy 日志仍返回 `type=MAINTENANCE, legacy=true`，前端显示「历史记录（未结构化）」小标签，不伪造字段。

### 7.3 DDL 迁移

- 新表由 `create_all()` 建；`creatures` 加 `tank_id INTEGER NULL`（`_ensure_columns`）；
- `maintenance_logs` 已有 `event_type`/`metadata_json` 两列（前一批设计），**不再新增列**；
- 每 owner 创建默认 Tank（幂等：`is_default=1` 不存在才建）。

---

## 8. 前端增量

| 状态 | 文件 | 职责 |
|---|---|---|
| 🆕 | `frontend/src/components/livestock/LivestockEventPanel.tsx` | 生物档案页「加鱼记录」：品种/数量/体长/单价/日期/原因列表 + 新增 |
| 🆕 | `frontend/src/components/livestock/LivestockEventFormDrawer.tsx` | 新增/编辑加鱼事件（移动端底部抽屉、`inputMode="decimal"`、单位后缀 cm/元） |
| 🆕 | `frontend/src/components/water/WaterChangePanel.tsx` | 水质页「换水记录」：升数/水类型/温度/除氯/添加剂/换水比例 |
| 🆕 | `frontend/src/components/water/WaterChangeFormDrawer.tsx` | 换水表单：水类型下拉、除氯开关+产品、添加剂动态行、换水比例实时计算 |
| 🆕 | `frontend/src/components/timeline/TimelineList.tsx` | 统一时间线：细线 + 圆点 + 类型标签 + 详情摘要，倒序分页 |
| 🆕 | `frontend/src/components/tank/TankSettingsCard.tsx` | 缸容/建缸日/目标水质带设置 |
| 🆕 | `frontend/src/api/{tanks,livestockEvents,waterChanges,timeline}.ts` | 对应 API 封装 |
| 🆕 | `frontend/src/types/{tank,livestockEvent,waterChange,timeline}.ts` | 强类型 DTO |
| ✏️ | `frontend/src/pages/CreaturesPage.tsx` | 增加「加鱼记录」区块与统计（平均体长/累计投入） |
| ✏️ | `frontend/src/pages/AquariumPage.tsx` | 增加「换水记录」「缸体设置」区块、换水比例 |
| ✏️ | `frontend/src/pages/MaintenancePage.tsx` | 快捷记录改走 typed event API；保留周期任务打卡 |
| ✏️ | `frontend/src/pages/DashboardPage.tsx` | 接入统一时间线摘要（最近 5 条） |

交互与视觉：
- 表单深色编辑风：1px 细线、4–6px 圆角、衬线小标题、暖金主按钮；移动端 Drawer `anchor="bottom"` 全宽、数字键盘、单位后缀固定右侧、不溢出。
- 换水比例条：细进度条 + 百分比（如 20L/60L = 33%），超 100% 用 `--warn` 弱提示；超 200% 弹二次确认。
- 时间线：按日期分组（「今天 / 昨天 / 6月12日」），每条左侧 6px 圆点颜色按 type（livestock `--temp`、water `--ph`、maintenance `--accent`、reading `--tds`），无动画闪烁。

---

## 9. 增量任务分解（最小变更）

### D01 · Tank 聚合与类型化事件数据层（P0）
- 🆕 `backend/app/models/{tank,livestock,water}.py`、`backend/app/repositories/{tank_repo,livestock_event_repo,water_change_repo}.py`、`backend/app/domain/{livestock,water}/{__init__,events}.py`、`backend/app/schemas/{tank,livestock_event,water_change}.py`
- ✏️ `backend/app/models/__init__.py`、`repositories/__init__.py`、`schemas/__init__.py`、`models/creature.py`（+`tank_id` 可空）、`db/init_db.py`（建默认缸、列迁移）
- 验收：新旧库启动正常；每 owner 有且仅一个默认缸；事件表约束（count>0、size>0、volume>0）生效；`client_request_id` 重复插入不重复。

### D02 · 事件应用服务与 API + 统一时间线（P0，依赖 D01）
- 🆕 `backend/app/services/{livestock_service,water_service,timeline_service}.py`、`backend/app/api/{tanks,livestock,water,timeline}.py`
- ✏️ `backend/app/services/creature_service.py`（复用 upsert）、`api/router.py`、`middleware/errors.py`（3002 需确认）
- 验收：71–83 API 可用；加鱼自动增/减档案；换水比例正确、超 2 倍返回 409；时间线归并排序与游标分页正确。

### D03 · 前端记录与时间线（P0，依赖 D02）
- 🆕 第 8 节 8 个组件 + 4 个 api + 4 个 types；✏️ 4 个页面
- 验收：加鱼/换水/一次性维护记录完整闭环；移动端底部抽屉与数字键盘可用；时间线分页；深色编辑风无溢出。

### D04 · 旧数据迁移与 legacy 兜底（P0，依赖 D01）
- 🆕 `backend/app/services/event_migration_service.py`
- ✏️ `db/init_db.py`、`utils/timeutil.py`（如需日期解析）
- 验收：旧 `metadata_json` 可解析项全部搬迁且幂等；失败项保留原日志并标记 legacy；迁移前自动备份；`event_migration_version=1`。

### D05 · 联调、测试与文档（P0，依赖 D02–D04）
- 🆕 `backend/tests/test_domain_events.py`（约束/幂等/联动/时间线/迁移/owner 隔离）
- ✏️ `docs/API.md`（71–86）、`README.md`、`docs/INSIGHT_FEATURES_DESIGN.md`（X03 改为 typed event）、三份既有设计互引
- 验收：pytest 全绿 + build 零错误；两账户事件隔离；旧库迁移回归；Docker/CI 不变。

依赖图：

```mermaid
graph LR
    D01["D01 Tank+事件数据层"] --> D02["D02 服务/API/时间线"]
    D01 --> D04["D04 旧数据迁移"]
    D02 --> D03["D03 前端"]
    D02 --> D05["D05 测试文档"]
    D03 --> D05
    D04 --> D05
```

> 与既有任务的关系：D01 可与 `INSIGHT_FEATURES_DESIGN.md` 的 X03 合并执行（X03 原 metadata_json 方案作废）；D03 复用 `MetricGauge`/`FreshnessLabel` 的样式 token，不新增设计语言。

---

## 10. 待明确事项

| # | 事项 | 当前处理 | 需确认 |
|---|---|---|---|
| G1 | 是否记录每条鱼的个体（昵称/单独体长） | v1 按批记录（species+count+平均体长），个体级留 P2 `livestock_individuals` | 用户 |
| G2 | 多缸是否本期启用 | v1 每账户一个默认缸，表结构支持多缸；事件必须带 tank_id | 用户 |
| G3 | 加鱼是否记支出/累计投入 | `unit_price` 已存，前端显示「累计投入」；不建财务模块 | 用户 |
| G4 | 换水是否自动生成水质读数 | `writeReadings` 默认 false，可选开启 | 用户 |
| G5 | 事件编辑/删除是否回滚档案数量 | v1 不回滚（避免链式错误），删除仅删事件；需显式修正档案 | 用户 |
| G6 | 旧数据无法解析的比例 | 迁移前先 dry-run 输出统计到日志，失败项标 legacy | 用户可复核 |

---

**文档结束** · 架构师：高见远（Gao）· 本文档覆盖 `INSIGHT_FEATURES_DESIGN.md` X03 的 metadata_json 写法；与多账户/指标/开关设计互引且不改变其约束。
