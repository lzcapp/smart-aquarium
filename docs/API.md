# REST API 参考

## 通用约定

- 基址：开发态 `http://127.0.0.1:5173/api`（Vite 代理），生产态 `http://127.0.0.1:8000/api`。
- 认证：除 `GET /api/health` 与 `/api/auth/{register,login,refresh,csrf}` 外，所有接口需在请求头携带 `Authorization: Bearer <accessToken>`；access token 15 分钟过期，前端拦截 401 后凭 httpOnly refresh Cookie 静默换发一次。
- 除 `GET /api/health` 外，所有响应体为统一信封：

  ```json
  { "code": 0, "data": {}, "message": "ok" }
  ```

- 错误信封：`{ "code": 4001, "data": null, "message": "脱敏后的原因" }`。
- 字段命名：JSON 一律 camelCase；枚举值大写。
- 时间：ISO8601 UTC（`2025-06-01T02:30:00Z`）；业务日期 `YYYY-MM-DD`。
- 错误码：`0` 成功；`1001` 参数（HTTP 400）；`2001` 未找到（404）；`3001` 冲突（409）；`4001` 数据源不可用（503）；`5001` 内部错误（500）；`6001` 未认证（401）；`6002` 跨账户（404 语义，不泄露存在性）；`6003` 主密钥缺失（500）。
- 账户隔离：所有数据按登录账户 `owner_id` 过滤，请求体不接受 `owner_id`；按 id 访问跨账户记录返回 404。

## 接口清单

| # | 方法 | 路径 | 说明 | 成功 data |
|---|---|---|---|---|
| 1 | GET | `/api/health` | 健康检查（裸响应） | `{"ok":true}` |
| 2 | GET | `/api/status` | 当前数据源状态 | `SourceStatusDTO` |
| 3 | GET | `/api/dashboard/summary` | 仪表盘聚合 | `DashboardSummaryDTO` |
| 4 | GET | `/api/creatures` | 生物列表（`category?`,`status?`） | `{items,stats}` |
| 5 | GET | `/api/creatures/{id}` | 生物详情 | `CreatureDTO` |
| 6 | POST | `/api/creatures` | 新增生物（201） | `CreatureDTO` |
| 7 | PUT | `/api/creatures/{id}` | 编辑生物 | `CreatureDTO` |
| 8 | DELETE | `/api/creatures/{id}` | 删除生物 | `{deleted:true}` |
| 9 | GET | `/api/maintenance` | 任务列表（`view=pending\|all`） | `{items,stats}` |
| 10 | GET | `/api/maintenance/{id}` | 任务详情 | `MaintenanceDTO` |
| 11 | POST | `/api/maintenance` | 新增任务（201） | `MaintenanceDTO` |
| 12 | PUT | `/api/maintenance/{id}` | 编辑任务 | `MaintenanceDTO` |
| 13 | DELETE | `/api/maintenance/{id}` | 删除任务 | `{deleted:true}` |
| 14 | POST | `/api/maintenance/{id}/check-in` | 一键打卡 | `{task,log}` |
| 15 | GET | `/api/readings` | 趋势（`metric?`,`days`,`from?`,`to?`,`source?`） | `{items,targetBand,range}` |
| 16 | GET | `/api/readings/latest` | 最新值（`metrics=WATER_TEMP,PH,TDS`） | `{metrics}` |
| 17 | POST | `/api/readings` | 手动补录（201，强制 MANUAL） | `ReadingDTO` |
| 18 | DELETE | `/api/readings/{id}` | 删除记录（非 MANUAL 409） | `{deleted:true}` |
| 19 | GET | `/api/devices` | 设备列表 | `{items,source}` |
| 20 | GET | `/api/devices/{id}/energy` | 耗电（`days=7`） | `{points}` |
| 21 | POST | `/api/devices/{id}/command` | 开关（`ON`/`OFF`） | `CommandResultDTO` |
| 22 | POST | `/api/scenes/{sceneId}/run` | 触发场景 | `CommandResultDTO` |
| 23 | GET | `/api/datasource/sources` | 四种数据源描述 | `{sources}` |
| 24 | POST | `/api/datasource/test` | 测试连接（`{kind}`） | `TestResultDTO` |
| 25 | PUT | `/api/datasource/mode` | 切换模式（`{mode}`） | `SourceStatusDTO` |
| 26 | PUT | `/api/datasource/credentials` | 保存凭证 | `{savedKeys,message}` |
| 27 | POST | `/api/datasource/refresh` | 强制重探并重载 .env | `SourceStatusDTO` |
| 28 | GET | `/api/settings` | 读取设置 | `SettingsDTO` |
| 29 | PUT | `/api/settings` | 更新设置 | `SettingsDTO` |
| 30 | GET | `/api/export` | 导出（`format=json\|csv`） | 文件流 |

## 指标绑定增量接口（31–38）

| # | 方法 | 路径 | 说明 | 成功 data |
|---|---|---|---|---|
| 31 | GET | `/api/metrics/dictionary` | 语义指标字典（分组、单位、颜色 token、别名） | `{version,groups,aliases}` |
| 32 | GET | `/api/metric-bindings` | 绑定列表（按语义/首选/优先级排序） | `{items}` |
| 33 | GET | `/api/metric-bindings/options` | 来源→设备→属性级联选项（无凭证值） | `{sources,virtualProperties}` |
| 34 | POST | `/api/metric-bindings` | 新增绑定（201 / 400 / 409） | `MetricBindingDTO` |
| 35 | PUT | `/api/metric-bindings/{id}` | 编辑绑定 | `MetricBindingDTO` |
| 36 | DELETE | `/api/metric-bindings/{id}` | 删除绑定 | `{deleted:true}` |
| 37 | POST | `/api/metric-bindings/{id}/set-primary` | 设为首选（同语义互斥） | `MetricBindingDTO` |
| 38 | POST | `/api/metric-bindings/reset` | 恢复默认仿真绑定 | `{items}` |

现有接口兼容增强：

- `GET /api/readings` 的 `metric` 接受注册表全部 key（含 `INDOOR_TEMP` / `OUTDOOR_TEMP` 等别名）；`items[]` 增加 `propertyKey`、`bindingId`；响应新增 `definitions`、`groups`，保留 `targetBand`。
- `GET /api/readings/latest` 的 `metrics` 支持动态语义 key，同时保留 `waterTemp` / `ph` / `tds`。
- `GET /api/dashboard/summary` 保留原字段，新增 `metricGroups`、`targetBands`。

语义指标 key：`WATER_TEMP`、`PH`、`TDS`、`INDOOR_TEMP`、`INDOOR_HUMIDITY`、`OUTDOOR_TEMP`、`OUTDOOR_HUMIDITY`、`POWER_W`、`ENERGY_KWH`、`FILTER_LIFE_PERCENT`、`FILTER_REMAINING_HOURS`（13 条定义 / 5 分组，另支持 `CUSTOM_*`）；旧 `AIR_TEMP` / `HUMIDITY` 为别名，查询时自动展开。绑定候选按「首选 → priority 升序 → id 升序」尝试，全部失败才落仿真并将 `quality` 标为 `SIMULATED`。寿命指标来源优先级：米家属性 → 手动 → 维护周期推导（`quality=DERIVED`，note 注明，无到期日返回 null）。所有记录含 `ageSeconds` / `stale`（后端计算，温湿度 900s、寿命 86400s）。

## 认证接口（58–64）

| # | 方法 | 路径 | 说明 | 成功 data |
|---|---|---|---|---|
| 58 | POST | `/api/auth/register` | 注册（201；首个注册者成为 bootstrap） | `{user,accessToken}` |
| 59 | POST | `/api/auth/login` | 登录 | `{user,accessToken,mustChangePassword}` |
| 60 | POST | `/api/auth/refresh` | 用 httpOnly Cookie 静默换发 | `{accessToken}` |
| 61 | POST | `/api/auth/logout` | 登出并清 Cookie | `{ok:true}` |
| 62 | GET | `/api/auth/me` | 当前账户（不含密码哈希） | `UserDTO` |
| 63 | POST | `/api/auth/change-password` | 改密（递增 token_version） | `{ok:true}` |
| 64 | GET | `/api/auth/csrf` | 下发 CSRF token | `{csrfToken}` |

`UserDTO`：`{id,email,displayName,isBootstrap,mustChangePassword,createdAt}`。

## 指标定义与分组接口（49–54）

| # | 方法 | 路径 | 说明 | 成功 data |
|---|---|---|---|---|
| 49 | GET | `/api/metric-definitions` | 定义与分组列表 | `{items,groups}` |
| 50 | POST | `/api/metric-definitions` | 新增 `CUSTOM_*` 指标（201） | `MetricDefinitionDTO` |
| 51 | PUT | `/api/metric-definitions/{key}` | 编辑定义（系统定义保护） | `MetricDefinitionDTO` |
| 52 | DELETE | `/api/metric-definitions/{key}` | 删除自定义定义（系统定义 409） | `{deleted:true}` |
| 53 | POST | `/api/metric-groups` | 新增分组（201） | `MetricGroupDTO` |
| 54 | DELETE | `/api/metric-groups/{key}` | 删除空分组（系统分组 409） | `{deleted:true}` |

## 自定义开关接口

| 方法 | 路径 | 说明 | 成功 data |
|---|---|---|---|
| GET | `/api/custom-switches` | 开关列表（无凭证空） | `{items,source,total}` |
| GET | `/api/custom-switches/catalog` | 10 类系统分类 + 图标 + 命令映射 | `{categories,icons,commandMapDefaults}` |
| GET | `/api/custom-switches/options` | 可绑定来源/设备（无凭证空） | `{sources,virtualProperties}` |
| POST | `/api/custom-switches` | 新增开关（201 / 409 重名） | `CustomSwitchDTO` |
| PUT | `/api/custom-switches/{id}` | 编辑开关 | `CustomSwitchDTO` |
| DELETE | `/api/custom-switches/{id}` | 删除开关 | `{deleted:true}` |
| POST | `/api/custom-switches/reorder` | 重排（`{ids}`） | `{items,...}` |
| POST | `/api/custom-switches/{id}/command` | 控制（`ON`/`OFF`/`SET_LEVEL`+value；GAUGE 返回 1001） | `CommandResultDTO` |
| POST | `/api/custom-switches/batch` | 批量控制 | `{results,succeeded,failed}` |
| POST | `/api/custom-switches/import` | 从已发现真实设备导入（无凭证 imported=0） | `{items,imported,skipped}` |
| GET | `/api/custom-switches/{id}/energy` | 开关耗电（`days=7`） | `{points}` |

`CustomSwitchDTO` 控制模式：`SWITCH`（二态按钮）、`LEVEL`（档位下拉，下发 `SET_LEVEL`+`value`）、`GAUGE`（只读量表）。`CommandResultDTO` 在旧字段上新增 `requestedValue`/`actualValue`/`levelLabel`/`mode`。无凭证时列表为空、options 为空、状态回读失败显示 `UNKNOWN`，绝不填仿真值。旧 `/api/switches` 为兼容别名。

## 洞察功能接口（65–70）

| # | 方法 | 路径 | 说明 | 成功 data |
|---|---|---|---|---|
| 65 | GET | `/api/health-score` | 养缸健康分（只读计算） | `{score,grade,components,evaluatedAt,source}` |
| 66 | GET | `/api/reports/weekly` | 周报（`offset=0`,`includeSimulated=false`） | `WeeklyReportDTO` |
| 67 | GET | `/api/anomalies` | 异常列表（`hours=168`） | `{items}` |
| 68 | POST | `/api/anomalies/recompute` | 强制重算异常 | `{items,evaluatedAt}` |
| 69 | GET | `/api/maintenance/timeline` | 维护时间线（`from?`,`to?`,`type?`,`limit=50`） | `{items:MaintenanceRecordDTO[]}` |
| 70 | POST | `/api/maintenance/records` | 一次性维护记录（201） | `MaintenanceRecordDTO` |

- **氨氮/亚硝酸盐**：`POST /api/readings` 支持 `metric=NH3`/`NO2`（`quality=MANUAL`），无新增接口。仿真源不生成，避免伪告警。
- **健康分**：权重存 `app_settings.health_score_weights`（水温30/pH15/氨氮15/亚硝酸盐15/维护15/新鲜度10）；`source` 为 `REAL`/`PARTIAL`/`NO_DATA`；`grade` 为 优≥85 / 良≥70 / 注意≥50 / 告急<50。
- **异常检测**：规则存 `app_settings.anomaly_rules`，默认 4 条（`TEMP_RISE_24H`/`PH_DROP_3D`/`TEMP_DEVIATION_7D`/`TOXIN_SPIKE`）。返回的 `kind="ANOMALY"`，与阈值告警（`kind="THRESHOLD"`）合并进仪表盘 alert 区。同 `code+metric` 窗口内去重。
- **SIMULATED 排除**：健康分与异常检测一律过滤 `quality=SIMULATED`；周报默认排除，可 `includeSimulated=true` 纳入。
- **维护联动**：`MaintenanceRecordCreate` 支持 `creature{name,category,count,addedOn,unitPrice}`，加鱼/加水草时同事务联动 creatures（同名同分类累加，否则新建）。

## 领域模型接口（71–86）

> 类型化领域事件替代 `maintenance_logs.metadata_json`。`maintenance_logs` 的 `event_type`/`metadata_json` **冻结为只读**（仅历史迁移读取），新记录一律走类型化事件表。

| # | 方法 | 路径 | 说明 | 成功 data |
|---|---|---|---|---|
| 71 | GET | `/api/tanks` | 鱼缸列表（默认缸在前） | `{items:TankDTO[]}` |
| 72 | POST | `/api/tanks` | 新增鱼缸（201 / 409 重名） | `TankDTO` |
| 73 | PUT | `/api/tanks/{id}` | 编辑鱼缸 | `TankDTO` |
| 74 | DELETE | `/api/tanks/{id}` | 删除鱼缸（有事件时 409） | `{deleted:true}` |
| 75 | GET | `/api/livestock-events` | 生物事件（`type?`,`species?`,`from?`,`to?`,`cursor?`） | `{items,nextCursor,stats{totalAdded,avgSizeCm}}` |
| 76 | POST | `/api/livestock-events` | 新增生物事件（ADD 联动档案；幂等；201） | `LivestockEventDTO` |
| 77 | PUT | `/api/livestock-events/{id}` | 编辑事件（不回滚档案） | `LivestockEventDTO` |
| 78 | DELETE | `/api/livestock-events/{id}` | 删除事件 | `{deleted:true}` |
| 79 | GET | `/api/water-changes` | 换水事件（`type?`,`from?`,`to?`,`cursor?`） | `{items,nextCursor,stats{totalVolumeL,changeCount}}` |
| 80 | POST | `/api/water-changes` | 新增换水事件（超容 409 3002；幂等；201） | `WaterChangeDTO` |
| 81 | PUT | `/api/water-changes/{id}` | 编辑换水事件 | `WaterChangeDTO` |
| 82 | DELETE | `/api/water-changes/{id}` | 删除换水事件 | `{deleted:true}` |
| 83 | GET | `/api/timeline` | 统一时间线（`from?`,`to?`,`types?`,`cursor?`,`limit=30`） | `{items:TimelineItemDTO[],nextCursor}` |
| 86 | GET | `/api/livestock-events/stats` | 按物种聚合（`from?`,`to?`） | `{bySpecies,totalAdded,totalRemoved}` |

- **Tank**：每账户自动创建唯一默认缸（`isDefault=true`）；`totalVolumeL>0`，目标温度/pH/TDS 带上限须大于下限。删缸前若有生物/换水事件返回 409 3001。
- **livestock_events** 字段：`eventType`(ADD/REMOVE/DEATH/TRANSFER/SICK/RECOVER)、`speciesName`、`category`、`count>0`、`sizeCm>0|null`（单尾平均体长）、`unitPrice`、`eventDate`、`reason`、`clientRequestId`。字段级 CHECK 约束在库层强制。
- **加鱼联动**：ADD 同事务 upsert `creatures`（同名+同 category+ACTIVE 累加，否则新建并回填 `creatureId`）；REMOVE/DEATH/TRANSFER 减数量，超过档案数返回 409；SICK/RECOVER 仅改状态。
- **water_change_events** 字段：`eventType`(CHANGE/TOP_UP)、`volumeL>0且≤2000`、`waterType`(TAP/RO/MINERAL/AGED/DEIONIZED/OTHER)、`waterTempC 0–45`、`dechlorinated`、`additivesJson`(结构化数组)、`phBefore/After 0–14`、`tdsBefore/After≥0`。
- **换水约束**：`changeRatio = volumeL / tank.totalVolumeL` 仅在 DTO 计算不落库；`volumeL > 缸容×2` 返回 409 `3002`，需 `confirmLargeVolume=true` 放行；`waterType=TAP` 且未除氯返回 `warning`（不阻断）。
- **幂等**：所有 POST 必带 `clientRequestId`，重复返回已存在记录（不重复写）。
- **时间线**：应用层归并生物/换水/维护/读数，`TimelineItemDTO{id:"livestock:12",type,typeLabel,occurredAt,title,summary,details,sourceQuality,legacy}`，倒序游标分页；旧 `metadata_json` 未迁移项 `legacy=true` 显示「历史记录（未结构化）」。
- **领域隔离**：`livestock/water` 服务走 `owner_id`；跨账户访问返回 404。`app/domain/<ctx>/` 仅含纯对象与领域事件，不依赖 ORM/仓储/API。

## 请求 / 响应示例

### 数据源状态

```http
GET /api/status
```

```json
{
  "code": 0,
  "data": {
    "mode": "AUTO",
    "activeSource": "SIMULATION",
    "sourceHealth": "OK",
    "isSimulation": true,
    "degradedReason": null,
    "sources": [
      {
        "kind": "CLOUD",
        "name": "米家云端",
        "configured": false,
        "health": "UNAVAILABLE",
        "detail": "尚未配置米家云端凭证",
        "capabilities": { "readMetrics": true, "readDevices": true, "controlDevice": true, "runScene": true, "statistics": true }
      }
    ],
    "updatedAt": "2025-06-01T02:30:00Z"
  },
  "message": "ok"
}
```

### 新增生物

```http
POST /api/creatures
Content-Type: application/json

{"name":"宝莲灯","category":"FISH","count":6,"addedOn":"2025-03-12","status":"ACTIVE","note":"状态活跃","unitPrice":18}
```

```json
{"code":0,"data":{"id":1,"name":"宝莲灯","category":"FISH","count":6,"addedOn":"2025-03-12","status":"ACTIVE","note":"状态活跃","unitPrice":18.0},"message":"ok"}
```

### 一键打卡

```http
POST /api/maintenance/2/check-in
Content-Type: application/json

{"doneOn":"2025-06-01","note":"已换水 1/3"}
```

响应 `data` 中 `task.nextDueOn` 与 `log.nextDueOn` 均为 `doneOn + intervalDays`。同一天重复打卡返回 `3001 / HTTP 409`。

### 手动补录并同图展示

```http
POST /api/readings
{"metric":"PH","value":6.7,"note":"测试剂测得"}
```

随后 `GET /api/readings?metric=PH&days=7` 的 `items` 同时包含 `quality=MANUAL` 与 `quality=SIMULATED` 记录，按 `ts` 升序排列。

### 设备控制（仿真）

```http
POST /api/devices/sim-filter/command
{"command":"ON"}
```

```json
{"code":0,"data":{"ok":true,"deviceId":"sim-filter","command":"ON","message":"仿真指令已模拟执行，未下发真实设备","executedAt":"2025-06-01T02:30:00Z","simulated":true},"message":"ok"}
```

### 保存凭证（不回显）

```http
PUT /api/datasource/credentials
{"kind":"CLOUD","fields":{"userId":"...","ssecurity":"...","deviceId":"...","serviceToken":"..."}}
```

```json
{"code":0,"data":{"savedKeys":["MIJIA_DEVICE_ID","MIJIA_SSECURITY","MIJIA_SERVICE_TOKEN","MIJIA_USER_ID"],"message":"已保存 4 个配置项，当前生效源：CLOUD"},"message":"ok"}
```

响应中不包含任何凭证值；服务端只更新根目录 `.env` 并热重载。

## DTO 字段

- `SourceStatusDTO`：`{mode, activeSource, sourceHealth, isSimulation, degradedReason, sources[], updatedAt}`
- `SourceDescriptorDTO`：`{kind, name, configured, health, detail, capabilities}`
- `DashboardSummaryDTO`：`{metrics, trend, todayTasks, devices, alerts, source, generatedAt}`
- `ReadingDTO`：`{id?, metric, value, unit, source, quality, ts, sourceDeviceId?, note?}`
- `CommandResultDTO`：`{ok, deviceId, command, message, executedAt, simulated}`
