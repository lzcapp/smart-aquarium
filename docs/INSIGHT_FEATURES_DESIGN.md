# 洞察功能增量设计（INSIGHT FEATURES DESIGN v1.0）

> 架构师：高见远（Gao）· 用户原话：「氨氮/亚硝酸盐录入、健康分、周报、异常检测等都可以做，还有维护记录（如换水、换棉、加鱼等）」
> 性质：对既有实现的第 4 批增量，**复用配置驱动指标体系**（`metric_definitions`/`metric_groups` DB 缓存、`MetricKey=string`、value_type/display_rule 驱动渲染），不另起炉灶。
> 关联文档：`ARCHITECTURE.md`（基线）、`METRIC_BINDING_DESIGN.md` v1.2（指标注册表/绑定/寿命/新鲜度）、`DEVICE_SWITCH_DESIGN.md` v1.2（开关）、`MULTIUSER_DESIGN.md`（账户隔离/加密凭证）、`DOMAIN_MODEL_DESIGN.md`（**加鱼/换水等一次性事件改走类型化事件表，本文 X03 的 metadata_json 写法已作废**）。
> 不变约束：多账户 owner_id=user_id、SQLite、API 信封 `{code,data,message}`、camelCase、凭证安全不变、仿真不伪装真实数据也不触发伪告警、深色编辑风 + 移动端、Docker/CI 不变。

---

## 0. 总体原则

1. **全部基于配置驱动指标体系**：氨氮/亚硝酸盐只是新增 `metric_definitions` 种子 + 现有 `POST /api/readings` 手动录入；趋势图/分组 Tab/阈值/新鲜度/告警都自动复用，无需新渲染分支。
2. **健康分/周报/异常检测都是「只读计算服务」**：读 `readings`/`maintenance_logs`/`creatures`/`app_settings`，动态计算，默认**不落库**（周报快照留 P2 可选），避免与源数据双写。
3. **仿真数据不参与告警与健康分扣分**：所有计算默认过滤 `quality != 'SIMULATED'`；趋势展示可含 SIMULATED 但标注来源。
4. **owner 隔离**：所有查询走 `BaseRepository(owner_id=current_user.id)`；任何服务不得绕过。

---

## 1. 氨氮 / 亚硝酸盐录入（成本最低）

### 1.1 方案

新增两条 `metric_definitions` 种子（`is_system=1`，`metric_definition_seed_version` 升为 "2" 增量补齐，不覆盖用户已改项）：

| key | 中文 | 单位 | 分组 | value_type | display_rule | reference_band | thresholds | 颜色 token |
|---|---|---|---|---|---|---|---|---|
| `NH3` | 氨氮 | mg/L | `TANK`/鱼缸内 | NUMBER | plain | `{min:0, max:0.02}`（参考 <0.02） | `{max:0.02, level:"WARN"}`（>0.02 WARN） | `--warn` |
| `NO2` | 亚硝酸盐 | mg/L | `TANK`/鱼缸内 | NUMBER | plain | `{min:0, max:0.1}`（参考 <0.1） | `{max:0.1, level:"WARN"}`（>0.1 WARN） | `--warn` |

- 录入走现有 `POST /api/readings`（`{metric:"NH3", value, unit:"mg/L", ts?, note?}`），服务层 `create_manual` 已支持任意注册表 key、强制 `source=MANUAL/quality=MANUAL`，**零新增 API**。
- 分组 Tab 与趋势图因 `metric_groups=TANK` + 配置驱动渲染自动出现，趋势图工具提示与卡片单位自动取字典。
- 仿真源**不生成** NH3/NO2（避免伪告警）；空库时该指标为空，仅显示「暂无数据」。

### 1.2 前端增量（极轻）

- 无需新组件：`MetricDefinitionEditor` 不开放系统定义删除；仪表盘分组 Tab 与趋势图自动渲染。
- 可选：在 `MetricGauge`/趋势图图例加单位后缀（已由字典 unit 支持）。

---

## 2. 养缸健康分（HealthScore）

### 2.1 数据模型

**不新增表**，纯计算。`HealthScoreService`（新增 `backend/app/services/health_score_service.py`）。

### 2.2 评分输入与权重

| 组件 code | 中文 | 权重 | 满分 | 数据来源 | 扣分逻辑 |
|---|---|---|---|---|---|
| `water_temp` | 水温 | 30 | 30 | `readings.latest(WATER_TEMP)` 且 quality≠SIMULATED | 偏离目标带 23–24°C：每偏离 0.5°C 扣 5 分（|Δ| 上限 3°C 扣满 30）；无数据按 stale 处理 |
| `ph` | 酸碱度 | 15 | 15 | `latest(PH)` | 参考 6.0–6.8：区间内满分；每超出 0.2 扣 5；>8.0 或 <5.5 扣满 |
| `nh3` | 氨氮 | 15 | 15 | `latest(NH3)` | ≤0.02 满分；0.02–0.1 线性扣至 5；>0.1 或 WARN 扣满；无数据=中性 8 分 |
| `no2` | 亚硝酸盐 | 15 | 15 | `latest(NO2)` | 同上（阈值 0.1） |
| `maintenance` | 维护 | 15 | 15 | `maintenance_tasks` overdue/pending 数 | 0 逾期 15；每 1 逾期扣 5；≥3 逾期扣满 |
| `freshness` | 数据新鲜度 | 10 | 10 | 各核心指标 `ageSeconds/stale` | 全部新鲜 10；1 个核心指标 stale 扣 3；≥3 个 stale 扣满 |

### 2.3 计算公式（伪代码）

```python
def score(user) -> dict:
    metrics = reading_service.latest(keys=[WATER_TEMP, PH, NH3, NO2], owner)
    overdue = maintenance_service.overdue_count(owner)
    stale_keys = [k for k,v in metrics.items() if v and v.stale]

    comp = {
        "water_temp": water_temp_score(metrics.get("WATER_TEMP")),
        "ph":        band_score(metrics.get("PH"), ref=(6.0, 6.8), step=0.2),
        "nh3":       threshold_score(metrics.get("NH3"), warn=0.02, warn_floor=0.1),
        "no2":       threshold_score(metrics.get("NO2"), warn=0.1,  warn_floor=0.3),
        "maintenance": max(0, 15 - 5*overdue),
        "freshness":  max(0, 10 - 3*len(stale_keys)),
    }
    total = round(sum(comp.values()), 1)
    grade = "优" if total>=85 else "良" if total>=70 else "注意" if total>=50 else "告急"
    return {"score": total, "grade": grade, "components": [...], "evaluatedAt": iso_utc()}
```

> 权重与扣分参数集中在 `app_settings` 的 `health_score_weights`（JSON，默认如 2.2 表），可配置不硬编码；`band_score`/`threshold_score` 共用 `metric_definitions` 的 reference_band/thresholds，保证与告警口径一致。

### 2.4 API

| # | 方法 | 路径 | 请求体 | 响应 `data` | 状态码 |
|---|---|---|---|---|---|
| 65 | GET | `/api/health-score` | — | `HealthScoreDTO`（见下） | 200 |

```python
class HealthScoreDTO(CamelModel):
    score: float
    grade: str                       # 优/良/注意/告急
    components: list[ScoreComponentDTO]
    evaluated_at: str
    source: str                      # "REAL" | "PARTIAL" | "NO_DATA"（无真实数据时提示）
class ScoreComponentDTO(CamelModel):
    code: str; label: str; score: float; weight: int
    max_score: int; reason: str; metric_key: str | None
```

### 2.5 前端

- 🆕 `frontend/src/components/dashboard/HealthScoreCard.tsx`：大字号分数 + 评级 + 环图（SVG stroke-dasharray，暖金 `--accent`，无 3D/发光）+ 明细列表（组件名/得分/原因）。
- ✏️ `DashboardPage.tsx`：主数据区顶部插入该卡；移动端环图缩至 96px 内、明细折叠为「查看明细」。
- ✏️ `frontend/src/api/healthScore.ts`（或并入 dashboard.ts）。

---

## 3. 周报（Weekly Report）

### 3.1 方案：动态计算，默认不落库

`WeeklyReportService`（新增 `backend/app/services/weekly_report_service.py`）按「周」聚合（周一 00:00 至周日 23:59，Asia/Shanghai）。**不落库**；如需历史快照留 P2（`reports` 表 + `snapshot_json`）。

### 3.2 API 与 DTO

| # | 方法 | 路径 | 参数 | 响应 `data` | 状态码 |
|---|---|---|---|---|---|
| 66 | GET | `/api/reports/weekly` | `offset=0`（0=本周，1=上周…）、`includeSimulated=false` | `WeeklyReportDTO` | 200 |

```python
class WeeklyReportDTO(CamelModel):
    period: PeriodDTO                 # {from, to, weekLabel:"2025-W23"}
    water_temp: MetricStatsDTO        # {min,max,avg,count}
    water_quality: dict[str, MetricStatsDTO | None]  # PH/TDS/NH3/NO2
    maintenance: MaintenanceStatsDTO  # {total, by_type:{type:count}, completed, overdue_ended}
    creatures: CreatureStatsDTO       # {active, total, added, removed}
    readings_added: int
    health_score_trend: list[DayScoreDTO]   # 近 7 日每日快照（当日无数据则 null）
    anomalies_count: int
    generated_at: str
```

数据来源：`readings`（按 `quality != SIMULATED` 过滤，除非显式 includeSimulated）、`maintenance_logs`、`creatures`、`anomaly_detector`、`health_score`。

### 3.3 前端

- 🆕 `frontend/src/pages/ReportsPage.tsx`（或首页卡片 + 独立路由 `/reports`）：周选择器、温区 min/max/avg、维护完成清单、健康分趋势折线、新增记录数。
- 🆕 `frontend/src/components/report/WeeklyReport.tsx`、`frontend/src/api/reports.ts`。
- ✏️ `SideNav.tsx` / `router/index.tsx` 增加「周报」入口（编号顺延为 07）；移动端单列、图表横向滚动。

---

## 4. 异常检测（基于历史基线）

### 4.1 与现有 AlertService 的关系：**共存并整合**

- `AlertService`：固定阈值即时判断（水温 <20/>30、功率 <5W、离线），保持现状。
- `AnomalyDetector`（新增 `backend/app/services/anomaly_detector.py`）：**基于历史基线/趋势**，输出 `kind="ANOMALY"` 的告警，与固定阈值告警合并进入仪表盘 alert 区与健康分扣分。
- 合并结果统一 `{level, code, kind:"THRESHOLD"|"ANOMALY", message, metric, value, detectedAt}`；仿真数据（quality=SIMULATED）**一律跳过检测**。

### 4.2 规则数据结构（存 `app_settings` 的 `anomaly_rules` JSON，可配置）

```json
{
  "rules": [
    {"code":"TEMP_RISE_24H","name":"24h 快速升温","enabled":true,
     "metric":"WATER_TEMP","window_h":24,"method":"SLOPE",
     "params":{"threshold":2.0,"unit":"°C"},"severity":"DANGER",
     "message":"水温 24 小时内上升 {delta}°C，请检查加热设备"},
    {"code":"PH_DROP_3D","name":"pH 连续下降","enabled":true,
     "metric":"PH","window_days":3,"method":"MONOTONIC_DROP",
     "params":{"total_drop":0.05,"min_points":3},"severity":"WARN",
     "message":"pH 连续 3 天单向下降 {delta}，注意水质酸化"},
    {"code":"TEMP_DEVIATION_7D","name":"偏离 7 日均值","enabled":true,
     "metric":"WATER_TEMP","window_days":7,"method":"MEAN_DEVIATION",
     "params":{"threshold":1.5,"min_points":4},"severity":"WARN",
     "message":"水温连续偏离近 7 日均值 {delta}°C，注意波动"},
    {"code":"TOXIN_SPIKE","name":"氨氮/亚硝酸盐突增","enabled":true,
     "metric":"NH3","metric_alt":"NO2","window_h":24,"method":"SPIKE",
     "params":{"factor":2.0,"min_abs":0.02},"severity":"WARN",
     "message":"{metric} 较上次读数突增 {delta}，请换水或检测过滤"}
  ]
}
```

### 4.3 检测算法（伪代码）

```python
def detect(user) -> list[AnomalyDTO]:
    alerts = []
    readings = reading_repo.query(owner, since=now-7d, sources=[MANUAL, REAL, LAN, CLOUD])
    readings = [r for r in readings if r.quality != "SIMULATED"]
    for rule in enabled_rules():
        if rule.method == "SLOPE": ...
        if rule.method == "MONOTONIC_DROP": ...
        if rule.method == "MEAN_DEVIATION": ...
        if rule.method == "SPIKE": ...
        if triggered: alerts.append(to_dto(rule, delta))
    return alerts
```

- 只对真实/手动数据检测；SIMULATED 直接过滤。
- 去重：同 `code+metric` 在窗口内只保留最新一条。

### 4.4 API

| # | 方法 | 路径 | 参数 | 响应 `data` | 状态码 |
|---|---|---|---|---|---|
| 67 | GET | `/api/anomalies` | `hours=168` | `{items: AnomalyDTO[]}` | 200 |
| 68 | POST | `/api/anomalies/recompute` | — | `{items, evaluatedAt}`（强制重算，供设置变更后刷新） | 200 |

`AnomalyDTO`：`{code, name, kind:"ANOMALY", level, metric, value, delta, detectedAt, message}`。

### 4.5 前端

- ✏️ `DashboardPage.tsx`：alert 区按 `kind` 分组展示（阈值/异常），异常加「基线」小标签。
- ✏️ `frontend/src/api/anomalies.ts`；`HealthScoreCard` 明细里异常数计入 maintenance/freshness 之外可加 `anomaly` 组件（P1）。
- 🆕 `frontend/src/pages/SettingsPage` 或现有设置页增加「异常规则」折叠列表（复用 `MetricDefinitionEditor` 风格，P1）。

---

## 5. 维护记录（换水 / 换棉 / 加鱼等）

### 5.1 type 枚举扩展（修改 `backend/app/models/enums.py`）

现有 `MaintenanceType` 已有 `WATER_CHANGE/FILTER_COTTON/...`，**新增**：

```python
ADD_FISH      = "ADD_FISH"        # 加鱼（生物事件）
ADD_PLANT     = "ADD_PLANT"       # 加水草（生物事件）
TRIM          = "TRIM"            # 修剪水草
EQUIPMENT     = "EQUIPMENT"       # 设备维护/更换
MEDICATION    = "MEDICATION"      # 用药/治疗
REMOVE_FISH   = "REMOVE_FISH"     # 移出鱼只
OTHER         = "OTHER"           # 已有
```

映射表 `MAINTENANCE_TYPE_LABEL` 补全中文。

### 5.2 maintenance_logs 增量（修改 `backend/app/models/maintenance.py`）

| 变更 | 说明 |
|---|---|
| `task_id` 改为 `nullable=True` | 允许「一次性维护记录」不挂在周期任务上（换水/加鱼都可是一次性事件） |
| 新增 `event_type VARCHAR(32) NULL` | 快照该次记录类型（与 task.type 冗余，避免 task 删除后丢失语义） |
| 新增 `metadata_json TEXT NULL` | 事件扩展载荷，例如加鱼 `{"creature_name":"宝莲灯","category":"FISH","count":2,"added_on":"2025-06-01"}` |
| 新增索引 `idx_maint_logs_owner_done` | `(owner_id, done_on DESC)` |

**迁移**：`db/init_db.py` 的 `_ensure_columns` 增加上述两列 + SQLite 修改 `task_id` 为可空的兼容处理（SQLite 改列约束需重建表；更简单做法：保留列，新建 `maintenance_logs` 用 `nullable=True` 时需 `ALTER` 不支持——**采用 SQLite 重命名重建该表**，或用 `event_type`/`metadata_json` 两列即可、`task_id` 保持 NOT NULL 而「一次性记录」隐式建一条一次性 task）。**推荐折衷**：为减少迁移风险，`task_id` 保持 NOT NULL，一次性记录由服务层自动创建一个 `interval_days=0`（即不重复）的 task 行作为父任务，再写 log；这样零表结构破坏，且时间线可关联任务。

> 最终采用折衷：**不把 task_id 改可空**；`maintenance_logs` 仅新增 `event_type`、`metadata_json` 两列；一次性记录由服务自动创建「一次性任务（interval_days=0，status=DONE，不参与到期计算）」后挂 log。

### 5.3 加鱼/加草联动 creatures 档案

`MaintenanceService.check_in(id, payload)` 扩展：

```python
class CheckInPayload(CamelModel):
    done_on: str | None = None
    note: str | None = None
    creature: CreatureEventPayload | None = None  # 仅 ADD_FISH/ADD_PLANT 时可用

class CreatureEventPayload(CamelModel):
    name: str; category: str; count: int = 1
    added_on: str | None = None; unit_price: float | None = None
```

- 当 task.type ∈ {ADD_FISH, ADD_PLANT} 且 payload.creature 存在：在同一事务内调用 `CreatureService` 查找同名+同 category 的活跃档案；存在则 `count += payload.count`，否则新建；`metadata_json` 记录快照与 creature_id。
- 加鱼/加草打卡后，仪表盘「活跃鱼只」统计随 `creatures` 更新自动变化。

### 5.4 维护记录时间线

| # | 方法 | 路径 | 参数 | 响应 `data` | 状态码 |
|---|---|---|---|---|---|
| 69 | GET | `/api/maintenance/timeline` | `from?`, `to?`, `type?`, `limit=50` | `{items: MaintenanceRecordDTO[]}`（倒序，含关联任务标题/类型/生物联动摘要） | 200 |
| 70 | POST | `/api/maintenance/records` | `{type, doneOn, note?, creature?}`（一次性记录） | `MaintenanceRecordDTO` | 201 / 400 |

`MaintenanceRecordDTO`：`{id, type, typeLabel, title?, doneOn, doneAt, note, metadata, creatureLink?}`。

### 5.5 前端

- 🆕 `frontend/src/components/maintenance/MaintenanceTimeline.tsx`：倒序时间线（细线 + 圆点 + 暖金强调当日），按类型小标签。
- 🆕 `frontend/src/components/maintenance/QuickLogDialog.tsx`：一次性「换水/换棉/加鱼/加水草/修剪/用药」快捷打卡，含加鱼/加草联动的品种+数量表单。
- ✏️ `MaintenancePage.tsx`：顶部加「+ 快捷记录」，主列表保留周期任务；移动端时间线单列、快捷记录底部抽屉。
- ✏️ `frontend/src/types/maintenance.ts`、`frontend/src/api/maintenance.ts`：新增类型与接口。

---

## 6. 数据模型 / 迁移总表

| 变更 | 文件 | 方式 |
|---|---|---|
| NH3/NO2 定义 | `metric_definition_seed` | 种子补齐，`metric_definition_seed_version="2"` |
| `MaintenanceType` 枚举扩展 | `backend/app/models/enums.py` | 代码增枚举（SQLite 存字符串无需迁移） |
| `maintenance_logs` + `event_type`/`metadata_json` | `backend/app/models/maintenance.py` | `_ensure_columns` 加两列 |
| 一次性任务策略 | `maintenance_service.py` | interval_days=0、status=DONE，不参与到期 |
| 健康分/周报/异常 | 无新表 | 纯计算服务 + `app_settings` 配置键 |

---

## 7. API 增量汇总（编号 65 起）

| # | 方法 | 路径 | 说明 |
|---|---|---|---|
| 65 | GET | `/api/health-score` | 健康分 |
| 66 | GET | `/api/reports/weekly` | 周报（动态） |
| 67 | GET | `/api/anomalies` | 异常列表 |
| 68 | POST | `/api/anomalies/recompute` | 强制重算 |
| 69 | GET | `/api/maintenance/timeline` | 维护时间线 |
| 70 | POST | `/api/maintenance/records` | 一次性维护记录 |

> 全部需认证、owner 隔离；信封 `{code,data,message}` + camelCase；错误码沿用（1001 参数 / 2001 未找到 / 6001 未认证 / 6002 跨账户）。NH3/NO2 录入复用现有 `POST /api/readings`（无新编号）。

---

## 8. 前端文件清单

| 状态 | 文件 |
|---|---|
| 🆕 | `frontend/src/components/dashboard/HealthScoreCard.tsx` |
| 🆕 | `frontend/src/pages/ReportsPage.tsx` |
| 🆕 | `frontend/src/components/report/WeeklyReport.tsx` |
| 🆕 | `frontend/src/components/maintenance/MaintenanceTimeline.tsx` |
| 🆕 | `frontend/src/components/maintenance/QuickLogDialog.tsx` |
| 🆕 | `frontend/src/api/healthScore.ts`、`frontend/src/api/reports.ts`、`frontend/src/api/anomalies.ts` |
| ✏️ | `frontend/src/pages/DashboardPage.tsx`（健康分卡 + 异常分组 alert） |
| ✏️ | `frontend/src/pages/MaintenancePage.tsx`（时间线 + 快捷记录） |
| ✏️ | `frontend/src/router/index.tsx`、`components/layout/SideNav.tsx`（周报入口 07） |
| ✏️ | `frontend/src/types/maintenance.ts`、`frontend/src/api/maintenance.ts` |

---

## 9. 增量任务分解（面向正在实现中的工程师）

### X01 · 氨氮/亚硝酸盐 + 健康分（P0，依赖：指标绑定 I05 已就绪）
- 修改：`metric_definition_seed`（+NH3/NO2、version=2）、`services/health_score_service.py`（新）、`schemas/health_score.py`（新）、`api/health_score.py`（新）、`api/router.py`
- 前端：`HealthScoreCard.tsx`、`api/healthScore.ts`、`DashboardPage.tsx`
- 验收：手动录入 NH3/NO2 后趋势图与分组 Tab 自动出现；健康分返回 0–100 + 评级 + 明细；SIMULATED 不参与扣分。

### X02 · 周报与异常检测（P0，依赖 X01 的 health_score 与 reading 查询）
- 新增：`services/weekly_report_service.py`、`services/anomaly_detector.py`、`schemas/{report,anomaly}.py`、`api/{reports,anomalies}.py`
- 修改：`dashboard_service.py`（合并 ANOMALY 告警）、`alert_service.py`（保留阈值、输出 kind）、`api/router.py`、`app_settings` 默认 `anomaly_rules`
- 前端：`ReportsPage/WeeklyReport`、`api/reports.ts`、`api/anomalies.ts`、`SideNav/router`、`DashboardPage` 异常分组
- 验收：`/api/reports/weekly` 聚合正确；默认 4 条异常规则触发/去重正确；SIMULATED 跳过；告警与健康分联动。

### X03 · 维护记录与生物联动（P0，依赖现有 maintenance + creatures）
> ⚠️ **已被 `DOMAIN_MODEL_DESIGN.md` 修订**：加鱼/换水/喂食/用药等一次性事件不再写入 `maintenance_logs.metadata_json`，改为 `livestock_events` / `water_change_events` 等类型化事件表；`maintenance_logs` 只保留周期任务打卡。本节仅保留「快捷记录入口 + 时间线 UI」的交互结论，数据模型以 DOMAIN_MODEL_DESIGN.md 第 3、7 节为准。
- 修改：`models/enums.py`（MaintenanceType 扩展）、`models/maintenance.py`（两列）、`db/init_db.py`（迁移）、`schemas/maintenance.py`、`services/maintenance_service.py`（check_in 联动 + 一次性记录 + timeline）、`api/maintenance.py`
- 前端：`MaintenanceTimeline.tsx`、`QuickLogDialog.tsx`、`MaintenancePage.tsx`、`types/api maintenance`
- 验收：换水/换棉/加鱼/加水草/修剪快捷记录；加鱼联动增/改 creatures；时间线倒序；旧库迁移无丢数据。

### X04 · 联调、测试与文档（P0，依赖 X01–X03）
- 新增：`backend/tests/test_insight_features.py`（健康分权重/周报聚合/异常规则/维护联动/owner 隔离）
- 修改：`docs/API.md`（65–70）、`docs/METRIC_BINDING_DESIGN.md`（互引 NH3/NO2/健康分）、`docs/DEVICE_SWITCH_DESIGN.md`（互引）、`docs/MULTIUSER_DESIGN.md`（互引）、`README.md`
- 验收：pytest 全绿 + build 零错误；多账户隔离回归；空 .env 下健康分显示 NO_DATA、异常不伪报、周报可生成（真实/手动数据为空时显示空态）。

依赖：`X01 → X02 → X04`；`X03` 可与 X01/X02 并行；均依赖指标绑定 I05 与多账户 U02 已完成。

---

## 10. 待明确事项

| # | 事项 | 当前处理 | 需确认 |
|---|---|---|---|
| R1 | 健康分权重是否要用户自定义 | 默认权重表存 `app_settings.health_score_weights`，可调 | 用户 |
| R2 | 周报是否落库快照 | v1 动态计算不落库；P2 可选快照 | 用户 |
| R3 | 异常检测窗口是否可配 | 规则 JSON 可配 window/params | 用户 |
| R4 | 加鱼/加草联动是自动还是提示 | 自动联动 + 记录快照；UI 二次确认 | 用户 |
| R5 | 健康分/异常是否含 SIMULATED | 一律排除（避免伪告警/伪健康） | 已按约束默认，用户可复核 |
| R6 | 周报「新增记录数」口径 | 本周新增 readings+maintenance_logs+creatures 计数 | 用户 |

---

**文档结束** · 架构师：高见远（Gao）· 本批功能完全复用配置驱动指标体系与多账户隔离；与既有三份设计冲突处以本文档增量条款为准。
