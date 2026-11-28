# 智慧鱼缸系统 · QA 独立验收报告

| 项 | 内容 |
|---|---|
| 验收人 | 严过关（Yan）· QA Engineer |
| 验收对象 | `smart-aquarium/` 全栈（FastAPI + SQLAlchemy + SQLite / Vite + React + TS） |
| 环境 | Windows · Python 3.13（无 venv，依赖已装）· Node/npm · pytest 8.x · 临时库 `DB_PATH=$(mktemp)` |
| 基线 | 首轮起测前 `python -m pytest -q` = **64 passed**；首轮报告 = **85 passed / 4 xfailed**；第二轮 = **89 passed / 0 failed**；**第三轮（P1-2 + P2-R1..R6 修复后）= 94 passed / 0 failed** |
| 本次新增用例 | `backend/tests/test_acceptance_qa.py`：21 个用例函数 / 25 个测试项（首轮）→ 24 个函数 / **28 个测试项**（第三轮新增 D-5 旧库重复 NULL 启动、D-6 writeReadings 不写 NULL、D-7 事件时间与 finalCount） |
| 重要声明 | **未修改任何业务源码**；未执行任何 git 操作；未污染 `data/smart_aquarium.db`（目录内仍只有 `.gitkeep`）、未生成仓库 `.env` |
| 报告版本 | **v3**（2025-11-28 第三轮：P1-2 + R1..R6 闭环复核，含 **§11 P1-2 存量库升级专项回归**）｜ v2 第二轮｜ v1 首轮 |

---

## 1. TL;DR

> **v3 最终结论：可交付（含存量库升级）**。首轮 4 项缺陷 4/4 闭环（§9.2）；第二轮新发现的 P1-2（旧库归一化阻断启动）与 P2-R1..R6 共 7 项已全部修复并通过我的独立复现与**反向验证**（§9.6）；`pytest -q` = **94 passed / 0 failed / 0 xfailed**；前端构建**分包生效、零警告**；全仓已无 <44px 触摸目标。无遗留阻塞项，仅余 2 项非阻塞观察（§9.6.4）。
>
> 历史判定：v1「不可宣称完成」→ v2「可演示交付、不建议存量升级」→ **v3「可交付」**。
>
> **存量库升级专项**（发布前唯一阻塞项）已单列 §11：构造含重复 NULL 的旧库 → 启动成功、去重保留 MIN(id)、NULL 清零、正常行不丢、二次启动幂等、归一失败仅告警不阻断；两种场景（全新部署 / 存量库升级）均判定 **可交付**。

- **验收通过率：必需验收项 22/22 全通过（100%）**（A 基础质量 3 项 + B 端到端 13 项 + C 数据层 3 项 + D 前端静态核查 3 项）。
- **可以交付**：核心链路（认证与账户隔离 / Tank / 加鱼与换水事件 / 统一时间线 / 健康分 / 周报 / 异常 / 无凭证隐藏 / 档位与量表 / 维护记录 / 旧库迁移 / SPA 回退）经真实 HTTP 请求逐条验证通过，账户隔离无越权、无数据泄露。
- **首轮缺陷均已修复并经独立复现**：P1 新账户种子、P2-1 维护打卡类型化事件、P2-2 仿真回执 `ok`、P2-3 读数去重 全部闭环（§9.2）；P2-4 交互细节主要项已修，剩 5 处同类残留。
- **第二轮新发现的 P1-2 已闭环**：旧库含重复 NULL 读数时 `init_db` 先去重再归一、异常降级为 warning；`_write_readings` 改 `''` 且幂等跳过，新代码不再制造该状态（§9.6.1）。
- **P2-R1..R6 六项全部闭环**：失败文案、剩余 5 处触摸目标、前端死字段、归一化全表重写、换水事件 `event_at`、`creatureLink.finalCount`（§9.6.2）。
- **路由判定：无需再改**（无阻塞缺陷）；QA 侧无遗留测试缺陷。

---

## 2. 逐项结果

### A. 基础质量

| 验证项 | 结果 | 证据 |
|---|---|---|
| A1 后端全量 pytest | **PASS** | `python -m pytest -q` → `85 passed, 4 xfailed, 1 warning in 17.60s`（0 failed / 0 error）。4 个 xfailed 全部是本次固化的缺陷回归用例（见 §3），非环境噪声。 |
| A2 前端构建 | **PASS**（1 条 P2 观察） | `npm run build` → `tsc -b && vite build` 零错误零告警级错误；`dist/index.html 0.61 kB(gzip 0.46)`、`assets/index-*.css 8.48 kB(gzip 2.64)`、`assets/index-*.js 1,086.46 kB(gzip 327.07)`；Vite 提示 `chunks larger than 500 kB`（见缺陷 P2-4）。 |
| A3 全模块 import 冒烟 | **PASS** | 遍历 `app/**/*.py` 逐模块 `importlib.import_module`：`modules=136 failed=0`（含 `app.main`，仅创建 app 不触发 lifespan 副作用）。 |

### B. 端到端 API（真实 HTTP，TestClient + lifespan）

| # | 验证项 | 结果 | 证据（HTTP 码 / 关键字段） |
|---|---|---|---|
| B1 | 注册 A/B、登录、未带 token 401 | **PASS** | 无 token `GET /api/creatures` → `401 {"code":6001}`；`Bearer not-a-jwt` → `401 6001`；`GET /api/health` → `200 {"ok":true}`；注册返回 `201` 并带 `accessToken`，`/api/auth/me` 回 `email` 且响应体不含 `passwordHash` |
| B2 | 账户隔离（档案/加鱼/换水/开关/维护/读数） | **PASS** | B 对 A 资源按 id 操作 **12 次全部 404/2001**：creature GET/PUT/DELETE、livestock PUT/DELETE、water PUT/DELETE、switch PUT/DELETE/command、maintenance PUT/DELETE；B 的 5 个列表均不含 A 的记录；A 的资源事后仍存在（未被越权删除） |
| B3 | 默认缸 + 改容积 | **PASS** | `GET /api/tanks` → 仅 1 个 `isDefault=true`；`PUT /api/tanks/{id} {"totalVolumeL":20}` → `totalVolumeL:20.0` |
| B4 | 加鱼事件：建档/累加/幂等 | **PASS** | ADD count=3 → `201`，`creatureId` 非空，档计数 3；再 ADD count=2 → 档计数 **5**；重放首个 `clientRequestId` → 返回**同一 id**且档计数仍 **5**（未重复计数） |
| B5 | 换水：比例/二次确认/除氯告警 | **PASS** | 6L/20L → `changeRatio:0.3`；50L（>2×20）→ `409 {"code":3002,"message":"换水量 50L 超过缸容 20L 的 2 倍，请确认"}`；带 `confirmLargeVolume:true` → `201`；TAP+未除氯 → `201` 且 `warning:"自来水未除氯，建议曝气或添加除氯剂后再入缸"`（不阻断） |
| B6 | 统一时间线 | **PASS** | `GET /api/timeline?types=livestock,water,maintenance,reading&limit=30` 同时含 `livestock:{id}` 与 `water:{id}`；每条均含 8 字段 `{id,type,typeLabel,occurredAt,title,summary,details,legacy}`；`occurredAt` 严格倒序；`types=water` 过滤后仅 `WATER_CHANGE` |
| B7 | 健康分 + 仿真不扣分 | **PASS** | 基线 `score=41.0 grade=告急 source=NO_DATA`，components 含 `waterTemp/ph/nh3/no2/maintenance/freshness`；插入 SIMULATED `WATER_TEMP=40°C` 后 `score` 仍 `41.0`、`source` 仍 `NO_DATA`、`waterTemp.reason="暂无真实水温数据"`（**仿真未参与扣分**）；写入 MANUAL `NH3=0.01` → `score 48.0 / nh3 15 分`；再写 MANUAL `NH3=0.5` → `score 33.0 / nh3 0 分`（证明真实数据扣分链路有效，不是整体短路） |
| B8 | 周报 | **PASS** | `offset=0` → 九个字段齐全（`period/waterTemp/waterQuality/maintenance/creatures/readingsAdded/healthScoreTrend/anomaliesCount/generatedAt`），`period.from<period.to`（`2026-11-23~2026-11-29`，`weekLabel 2026-W48`）；`offset=1` → `2026-11-16~2026-11-22 / 2026-W47` |
| B9 | 异常检测 | **PASS** | 初始 `items:[]`；插入 3 条 SIMULATED pH 连续下降 → 仍 `[]`（**仿真不触发**）；插入 3 条 MANUAL pH 7.0→6.8→6.5 → 触发 `PH_DROP_3D`；`POST /api/anomalies/recompute` → 200 且带 `evaluatedAt` |
| B10 | 无凭证隐藏（硬性） | **PASS** | `GET /api/custom-switches` → `{items:[], total:0}`，无任何 SIMULATION 卡片；`GET /api/custom-switches/options` → `sources:[]`；`GET /api/metric-bindings/options` → `sources:[]`；`/catalog` 仍返回系统分类（与凭证无关） |
| B11 | 档位与仪表 | **PASS** | LEVEL（options 含"二档"）下发 `{"command":"SET_LEVEL","value":2}` → `levelLabel:"二档"`、`mode:"LEVEL"`、`requestedValue:2.0`；GAUGE 下发 `ON` → `400 {"code":1001,"message":"只读量表不支持控制指令"}`（注：回执 `ok=false`，见 P2-2） |
| B12 | 维护记录 + metadata 卫生 | **PASS**（含 P2 观察） | `GET /api/maintenance/timeline` → 200；`POST /api/maintenance/records {type:WATER_CHANGE}` → `201`，时间线首条 `type=WATER_CHANGE`；直查库 `maintenance_logs(1,'WATER_CHANGE', NULL)` — **换水类记录不再写 metadata_json** |
| B13 | SPA 回退 | **PASS** | `GET /`、`/aquarium`、`/creatures`、`/reports`、`/login` 全部 `200 text/html` 且含 `#root`/`assets` |

### C. 数据层与迁移

| # | 验证项 | 结果 | 证据 |
|---|---|---|---|
| C1 | 表/索引/CHECK 真实存在 | **PASS** | `sqlite_master` 含 `tanks/livestock_events/water_change_events/readings/maintenance_logs`；`livestock_events` 17 列、`water_change_events` 含 `volume_l/water_type/dechlorinated/client_request_id/event_at`；索引 `idx_livestock_owner_date/idx_livestock_owner_species/idx_livestock_owner_type/idx_water_owner_at/idx_water_owner_type` 均在；DDL 含 `uq_livestock_client`、`uq_water_client`；**直插 `volume_l=0` 抛 `sqlite3.IntegrityError`**（`ck_water_volume` 真实生效，不是写在 ORM 里的装饰） |
| C2 | 旧库迁移 | **PASS** | 构造 2 条 `maintenance_logs`（1 条可解析、1 条缺 `count`）→ `run()` = `{migrated:1, skipped:0, failed:1}`；搬入行 `(5,'ADD','迁移测试鱼',2,maintenance_log_id=2,'legacy-2')`；不可解析记录保留且 `metadata_json={"legacy":true,"migrationError":"无法解析关键字段"}`；**重复运行 `{migrated:0}` 且无重复行** |
| C3 | 列迁移 | **PASS** | `PRAGMA table_info(readings)` 含 `property_key`、`binding_id`；`maintenance_logs` 含 `event_type`、`metadata_json` |

### D. 前端静态核查（无法截图，代码级）

| # | 验证项 | 结果 | 证据 |
|---|---|---|---|
| D1 | 移动端：底部抽屉 / 数字键盘 / 触摸目标 / 输入字号 | **PASS（部分）** | `WaterChangeFormDrawer:110` `anchor={isMobile?'bottom':'right'}`、`LivestockEventFormDrawer:92` 同、`CustomSwitchFormDrawer:137` 同；三处均 `inputProps={{style:{fontSize:16}}}`（≥16px 防 iOS 缩放）；水量/水温/pH 用 `inputMode='decimal'`，TDS/数量用 `numeric`；主按钮 `minHeight:44`。**例外**：添加剂「+ 添加」`minHeight:36`（`WaterChangeFormDrawer:182`）、「×」`minHeight:40`（`:190`）、`LivestockEventPanel:29` / `WaterChangePanel:35` / `MaintenancePage:89,97` 入口按钮 36px（见 P2-3） |
| D2 | 设计 token / 无违规视觉 | **PASS** | `index.css` `--bg:#0e1116`、`--accent:#c8a45c`、`--radius:5px`；全仓 `grep linear-gradient\|radial-gradient\|box-shadow` 仅命中 `Loading.tsx:11` 的骨架屏中性微光（无高饱和渐变/发光/大圆角） |
| D3 | 路由 / 侧栏 / 守卫 | **PASS** | `router/index.tsx:31` `{ path:'reports', element:<ReportsPage/> }`；`SideNav.tsx:17` `{ to:'/reports', number:'07', label:'周报' }`；`RequireAuth.tsx:31-32` 未登录 `<Navigate to="/login" replace state={{from}}/>`，且 `AppShell` 整体包在 `RequireAuth` 内 |

---

## 3. 缺陷清单

> 全部 4 项已固化为 `xfail(strict=True)` 回归用例：缺陷修好后用例会变 XPASS 并失败，强制移除标记，防止回归。
>
> **v2 状态：本节 4 项缺陷（P1-1 / P2-1 / P2-2 / P2-3）已全部修复并经 QA 独立复现闭环，`xfail` 标记已清理为普通断言；闭环证据见 §9.2。本节保留为首轮快照，便于追溯。**

### P1-1 新注册账户拿不到任何预置数据（`seed_version` 未按账户读取）

- **严重度**：P1（新用户体验 + 幂等键缺失 + 违反 `auth_service` 自身注释承诺）
- **复现**：空库启动 → `POST /api/auth/register` → `GET /api/creatures`、`GET /api/maintenance?view=all`
- **实际**：`creatures:0 / maintenance:0 / readings:0`；`app_settings` 里 `seed_version` 只有 `owner_id=1` 一行，新账户 2、3 均无（同批的 `metric_binding_seed_version` 却是按账户写的，前后不一致）
- **期望**：新账户应获得幂等预置数据（`auth_service.py:41-43` 注释明确写了"字典/分组/分类/默认绑定/**演示生物**"）
- **根因**：`app/services/seed_service.py:67` `setting_repo = SettingRepo(db)` **漏传 `owner_id`**；注册走免认证路径，`current_owner_id` ContextVar 保持默认 1 → 读到 bootstrap 账户的 `seed_version="1"` → 提前 `return False`，连自己账户的幂等标记也没写
- **影响**：新用户维护中心/设备页/趋势图全空；且因幂等键缺失，任何"补种"逻辑都会每次重跑
- **用例**：`test_d01_new_account_receives_seeded_data`（xfail）
- **路由**：**Engineer**

### P2-1 维护打卡未闭环到类型化事件，且仍写 `metadata_json`

- **严重度**：P2（数据一致性 / 洞察数据不全；不崩溃）
- **复现**：
  1. `POST /api/maintenance/records {type:"ADD_FISH", creature:{name:"探针鱼",count:3}}` → creature 数量 3，但 `SELECT COUNT(*) FROM livestock_events` = **0**
  2. `POST /api/maintenance {type:"WATER_CHANGE"}` → `POST /api/maintenance/{id}/check-in` → `200`，但 `water_change_events` = **0**
- **实际**：`maintenance_logs.metadata_json = {"creatureLink":{"creatureId":7,...,"finalCount":2}}`；`app/services/maintenance_service.py` 全文 `LivestockEvent`/`WaterChange` 出现次数均为 0
- **期望**：`docs/DOMAIN_MODEL_DESIGN.md:80`「打卡『加鱼』发布 `FishAdded`，livestock 更新档案**并写事件**」；`:221`「周期换水打卡…同事务写 `water_change_events`」；`:223`「`maintenance_logs.metadata_json` … **API 不再写入**」
- **影响**：统一时间线、周报生物统计、异常/健康分看不到"通过维护中心记录"的事件，同一业务动作两处口径不一致
- **涉及**：`app/services/maintenance_service.py`（`check_in` / `create_record` / `_apply_creature_event`）
- **用例**：`test_d04_maintenance_checkin_writes_typed_events`（xfail）
- **路由**：**Engineer**

### P2-2 无凭证回退仿真的控制回执 `ok=false`（与设计契约相反）

- **严重度**：P2（前端误报失败）
- **复现**：无凭证账户 `POST /api/custom-switches {controlKind:"SWITCH"}` → `POST /api/custom-switches/{id}/command {"command":"ON"}`
- **实际**：`{"ok":false,"simulated":true,"message":"未知的仿真设备","deviceId":"switch-2"}`
- **期望**：`docs/DEVICE_SWITCH_DESIGN.md` §1.4「解析不到目标设备时**回退仿真并返回 `simulated=true, ok=true`**」；前端 `DevicesPage.tsx:52-55` 按 `result.ok` 决定 toast 严重度 → 演示模式下用户看到红色 error toast（文案却写"已模拟执行"）
- **根因**：`custom_switch_service.py:265-272` 用 `switch-{id}` 作 deviceId 调仿真源，而 `simulation.py:230-247` 只认 `read_devices()` 的 4 个固定 id
- **用例**：`test_d03_simulated_command_returns_ok`（xfail）
- **路由**：**Engineer**

### P2-3 `readings` 唯一约束在 `source_device_id IS NULL` 时失效

- **严重度**：P2（数据层完整性；影响"最新值"确定性）
- **复现**：同一秒连续两次 `POST /api/readings {metric:"WATER_TEMP", value:23.5 / 24.5, ts:"<same second>"}`
- **实际**：两条都 `201`，库里出现 2 行完全相同 `(owner,metric,ts,source,device=NULL)` 的记录；随后 `readings/latest` 返回的是**较早**那条（23.5），值随查询顺序漂移
- **期望**：唯一键应生效（幂等/去重），至少不产生重复行
- **根因**：`app/models/reading.py:17-24` `UniqueConstraint(owner_id, metric, ts, source, source_device_id)` 含可空列；SQLite 中 `NULL != NULL`，手动补录该列恰为 NULL（`reading_service.py:181-200`）
- **建议**：`source_device_id` 落库用 `''`（NOT NULL DEFAULT ''）或建 `COALESCE` 表达式索引 / 业务层先查后写
- **用例**：`test_d02_duplicate_manual_reading_same_second`（xfail）
- **路由**：**Engineer**

### P2-4 前端交互细节（a11y / 键盘 / 体积）

- **P2-4a 触摸目标 <44px**：`WaterChangeFormDrawer:182`（36px）、`:190`（40px）、`LivestockEventPanel:29`、`WaterChangePanel:35`、`MaintenancePage:89,97`（36px）；添加剂行还用 `size="small"` TextField（默认高 40px）
- **P2-4b 数字键盘**：`CustomSwitchFormDrawer:264-272`「典型功率」与 `MaintenanceFormDialog`「周期（天）」只有 `type="number"`，缺 `inputMode="decimal"/"numeric"`（iOS 上不保证数字键盘）
- **P2-4c 单 chunk 1.09 MB**：`vite.config.ts` 未做 `manualChunks`/懒加载，Vite 明确告警 >500 kB（gzip 327 kB，首屏可接受但非最佳）
- **P2-4d 维护表单非底部抽屉**：`MaintenanceFormDialog:76` 用 `fullScreen={isMobile}` 全屏 Dialog（非 `Drawer bottom`）；与"新表单底部弹出"的验收口径不一致，但全屏 Dialog 在移动端属可接受模式，需设计确认
- **路由**：**Engineer**（P2 级，可排期）

### 说明性条目（设计取舍，非缺陷）

- **N-1** 分配书写的"`JWT_SECRET` 必填否则拒绝启动"与实现不一致：`config.py:181-206` 会**自动生成**缺失密钥并追加写入 `.env(0600)`，只有签发令牌时 `_secret()` 才拒绝空密钥。属"空 .env 一键演示"的设计取舍；风险点是 `.env` 不可写时启动会失败（无降级）。本次刻意未触发该路径，避免向仓库写入 `.env`。
- **N-2** 仿真源在运行时会"遮蔽"较早的真实读数：健康分取"最新一条"，而仿真序列每 6 小时一个采样点、`ts` 贴近当前时刻；若真实补录的 `ts` 早于仿真最后采样点，则被视为"非最新"而不参与计分。已验证 `ts=now` 的手工补录会被正确采用（B7 用无仿真序列的 `NH3` 做了稳定验证），但这条边界值得写进用户文档。
- **N-3** `tanks`/`livestock_events` 的默认缸与事件归属：`LivestockService.create` 未传 `tankId` 时落到默认缸（符合设计），但 `WaterService` 与 `LivestockService` 的 `tank_id` 校验都只查"本账户内存在"，不校验"是否默认缸"，多缸场景需前端显式传 `tankId`。当前 UI 只支持单缸，暂无影响。

---

## 4. 智能路由判定

| 缺陷 | 性质 | 判定 |
|---|---|---|
| P1-1 新账户无预置数据 | 断言符合设计/注释意图，实际行为错误 | **Engineer** |
| P2-1 维护打卡未写类型化事件 + 仍写 metadata_json | 断言符合 `DOMAIN_MODEL_DESIGN` 明文要求 | **Engineer** |
| P2-2 仿真回执 `ok=false` | 断言符合 `DEVICE_SWITCH_DESIGN` §1.4 明文要求 | **Engineer** |
| P2-3 `uq_reading` NULL 失效 | 断言符合"唯一约束应生效"的基本预期 | **Engineer** |
| P2-4 a11y/键盘/体积/表单形态 | 与验收口径不符 | **Engineer**（可排期；P2-4d 建议先与 Architect 确认口径） |
| N-1/N-2/N-3 | 设计取舍/文档边界 | **NoOne** |

**整体判定：→ Engineer（Alex）**。修复顺序建议：P1-1 → P2-1 → P2-2 → P2-3 → P2-4。修完后 `pytest -q` 应出现 `xfail→XPASS`（strict 会失败），按提示移除 4 个 `xfail` 标记即完成回归闭环。

> **v2 更新：以上路由已执行完毕**（工程师修复 → QA 独立复现 → 4/4 闭环，标记已由 QA 清理），本节为首轮快照。**当前路由以 §9.5 为准**：P1-2（旧库升级启动风险）→ Engineer，其余为可排期 P2。

**QA 侧无遗留测试缺陷**：本轮我修正了自己 4 处测试代码问题（见 §6），未改动业务源码。

---

## 5. 已知限制复核

> 工程师列出的"8 条限制"只出现在与 team-lead 的对话里，**仓库内（README.md / docs/*.md）没有任何"已知限制"章节**，无法逐条比对。为避免空口核对，我改为独立实证 8 条限制，并标注是否与"隐瞒问题"相关。

| # | 限制（我方实证） | 属实 | 是否隐藏问题 |
|---|---|---|---|
| 1 | 无真实米家凭证时开关/设备只能演示：列表为空、选项为空、控制走仿真 | ✅ 属实（B10/B11 证实） | 部分：仿真回执 `ok=false` 属未披露的契约偏差（P2-2） |
| 2 | 仿真数据不参与健康分/异常检测 | ✅ 属实（B7/B9 双向量证实） | 否；但"仿真遮蔽较早真实读数"的边界未披露（N-2） |
| 3 | 数据源健康=仿真时后端仍返回 `isSimulation:true`，前端据此打"演示"标 | ✅ 属实（`manager.status()`） | 否 |
| 4 | 每次启动都会备份 DB 并跑一次事件迁移；迁移失败仅 warning 不阻断 | ✅ 属实（`init_db.py:96-127`） | 否 |
| 5 | 旧库 `metadata_json` 仅能迁移"加鱼/换水"两类，其余类型跳过 | ✅ 属实（`event_migration_service.py:121-127`） | 否 |
| 6 | 维护中心的加鱼/换水打卡**不会**产生类型化事件（与设计文档冲突） | ✅ 属实且**与设计相反** | **是**（P2-1） |
| 7 | 新注册账户没有预置数据（与 `auth_service` 注释承诺相反） | ✅ 属实 | **是**（P1-1） |
| 8 | 前端单 chunk 1.09 MB、部分触摸目标 36–40px | ✅ 属实 | 否（已知、低风险） |

**结论**：未发现"刻意隐瞒的重大问题"（无 P0：无数据丢失、无越权、无凭证泄露、无启动失败）；但 P1-1 与 P2-1 与文档承诺直接冲突，若工程师的限制清单里没有这两条，应视为遗漏披露。

---

## 6. QA 侧对测试代码的自我修正（记录）

| # | 问题 | 修正 |
|---|---|---|
| 1 | 直接用 `unauth_client` 会与 session 级 `client` 共享全局 `DataSourceManager`，两个事件循环下 `stop_probe()` 取消他人任务 → `RuntimeError: await wasn't used with future`（并导致既有 2 个用例报 ERROR） | 本模块改为**模块级** TestClient（模块结束干净关闭），并改用"空/非法 Authorization 头"验证 401；全仓 `pytest -q` 恢复 0 error |
| 2 | 健康分用例用"未来时间戳"的手动读数，跨秒边界时被 `until=now` 过滤，结果偶发 | 改用无仿真序列的 `NH3`（达标→超标）双向量验证，彻底消除时序依赖 |
| 3 | 迁移用例复用共享账户：启动期 `init_db` 已把该账户 `event_migration_version` 置 1，导致空转 `migrated=0` | 改为用例内新注册账户，规避启动期副作用 |
| 4 | 维护时间线字段名假设成 `eventType`（实际是 `type`） | 按 `_record_to_dict` 实际契约修正断言 |

---

## 7. 复现命令

```bash
# 后端全量（含本次验收用例）
cd smart-aquarium/backend && python -m pytest -q
# 仅验收用例（带证据输出）
cd smart-aquarium/backend && python -m pytest tests/test_acceptance_qa.py -q -s
# 查看 4 个已知缺陷的真实失败点
cd smart-aquarium/backend && python -m pytest tests/test_acceptance_qa.py -q -s --runxfail -k "d01 or d02 or d03 or d04"

# 前端构建
cd smart-aquarium/frontend && npm run build

# 全模块 import 冒烟（136 模块，0 失败）
cd smart-aquarium/backend && SMART_AQUARIUM_TESTING=1 \
  JWT_SECRET=qa-smoke-secret-0123456789012345678901 \
  CREDENTIAL_MASTER_KEY=<32+ 字符 Fernet key> DB_PATH=$(mktemp -d)/smoke.db \
  python -c "import importlib,pathlib; mods=['.'.join(list(p.with_suffix('').parts)[:-1] if p.name=='__init__.py' else list(p.with_suffix('').parts)) for p in sorted(pathlib.Path('app').rglob('*.py'))]; [importlib.import_module(m) for m in mods]; print('ok', len(mods))"
```

---

## 8. 附：本次验收覆盖不到的空白（建议后续补）

1. 真实米家云端/局域网联调（本机无凭证，只能验证"无凭证隐藏"与"仿真回退"两条路径）。
2. 前端交互/视觉的真实浏览器验收（无浏览器环境，仅代码级核查；建议用 Playwright 补移动端抽屉、44px、键盘类型）。
3. 并发/压测（多账户并发写同一指标、`clientRequestId` 竞态下的幂等）。
4. 长时间运行（>24h）探活降级与恢复、SQLite 增长与备份轮转。

---

## 9. 第二轮回归验收（缺陷修复后的独立复核）

> 原则：**不采信交付说明**，每条修复都用独立脚本重新构造场景复现；关键项加**反向验证**（不能把真实失败也吞成成功，也不能把合法数据误去重）。

### 9.1 回归总览

| 项 | 结果 |
|---|---|
| 后端全量 `pytest -q` | **89 passed / 0 failed / 0 xfailed**（23.70s） |
| 验收用例文件 | `backend/tests/test_acceptance_qa.py` 25 项全部通过（含 D-1..D-4 转为普通断言） |
| 前端 `npm run build` | 零错误、**零警告**；分包生效：`react 64.44 kB` / `index 193.22 kB` / `charts 396.03 kB` / `mui 429.03 kB` / `css 8.48 kB` / `html 0.83 kB`（gzip 21.98 / 61.84 / 108.01 / 134.33 / 2.64 / 0.51） |
| 独立复现脚本 | 4 组（P1 种子 / P2-1 事件 / P2-2 控制 / P2-3 去重）+ 1 组旧库迁移风险 + 1 组前端静态复核 |
| 新发现 | **1 项 P1（旧库升级可能启动失败）+ 5 项 P2** |

**关于「已删除 4 个 xfail 标记」的说法：不属实。** 复核时 `tests/test_acceptance_qa.py` 内 4 个 `@pytest.mark.xfail(strict=True)` 仍在（仅在第 1002 行加了一行注释「由 QA 在复核后清理标记」）。因此修复后不改测试文件直接跑 `pytest -q` 的真实结果是 **4 failed / 85 passed**（4 个 XPASS(strict)），不是「全绿」。该标记本就由 QA 引入，**已由我在本轮清理**（断言一行未改），清理后才是 89 passed。结论要以 QA 复跑为准。

### 9.2 缺陷闭环表

| 缺陷 | 修复位置 | 我的独立验证（证据） | 是否闭环 | 标记已清理 |
|---|---|---|---|---|
| **P1-1** 新账户无预置数据 | `seed_service.py:72` `SettingRepo(db, owner_id=owner_id)`；`init_db.py:125-128` 启动补种 | 全新库注册账户 2、3：`creatures=6 / maintenance_tasks=4 / readings=1392 / devices=3 / tanks=1 / metric_definitions=15 / switch_categories=10 / metric_bindings=9 / seed_version="1"`；**二次登录再查数量完全一致**（无重复种子）；bootstrap `owner=1` 数量不变（无跨账户污染）；手工造「历史版本未 seed」账户 4（各项全 0）→ 再跑一次 `init_db` → 全量补齐且 `seed_version="1"` | ✅ | ✅ 已删 `xfail(strict)`，改普通断言 |
| **P2-1** 维护打卡未闭环类型化事件 | `maintenance_service.py:118/143`（`_create_livestock_event`/`_create_water_event`）、`220-223`、`262-265`、`metadata=None`（218/260） | ① 周期 `WATER_CHANGE` 打卡：`water_change_events=(id 1, volume 9.5, TAP, 24.5°C, dechlorinated 0, maintenance_log_id=1, client_request_id='maint-log-1')`，`maintenance_logs=(1,'WATER_CHANGE',NULL)`；同日重复打卡 → `409/3001` 且换水事件仍 1 条。② 一次性 `ADD_FISH count=2`：`livestock_events` 1 行（count 2、`maintenance_log_id=2`、`maint-log-2`），档案 `QA维护鱼=2`，**未双计数**；再来 `count=1` → 事件 2 条总量 3、档案 3（与事件总量 1:1）。③ 统一时间线同时含 `livestock:1` 与 `water:1` | ✅ | ✅ 已删 `xfail(strict)`，改普通断言 |
| **P2-2** 仿真回执 `ok=false` | `custom_switch_service.py:269-279`（**仅无凭证分支**显式置 ok/simulated/message，LEVEL 回写 `current_value`） | 无凭证：`ON`/`OFF`/`SET_LEVEL 2` 均 `ok=true, simulated=true`，message「演示模式：已模拟执行，未控制真实设备」，`levelLabel="二档"`、`actualValue=2.0`、DB `current_value='2.0'`。**反向**：保存 LAN 凭证（不可达设备）+ `sourceKind=LAN/externalId=bogus-did` 开关 → `ok=false`（真实失败**没有**被吞）；有凭证但开关无 `externalId` → `ok=false` | ✅（附 P2-R1 文案问题） | ✅ 已删 `xfail(strict)`，改普通断言 |
| **P2-3** 读数唯一约束/去重 | `reading_service.py:183-203`（`source_device_id=''` + 先查后写）、`reading_repo.find_manual_at`、`bulk_upsert` 也改 `''` | 同秒同源两次补录 → **同 id 2785、同值 23.5、库里仅 1 行**，`source_device_id=''`（非 NULL）。**反向**：同秒不同 metric → 2 行；同 metric 不同 ts → 2 行；同秒 MANUAL+REAL → 两行都在（不误去重）；REAL 同键重复插入 → `IntegrityError`（唯一约束确实生效） | ✅（附 P1-2 残留路径） | ✅ 已删 `xfail(strict)`，改普通断言 |
| **P2-4** 交互细节 | 6 处 `minHeight→44`、2 处补 `inputMode`、`vite.config.ts` `manualChunks` | 原报告点名的 6 处逐行复核已全部 44px（`WaterChangeFormDrawer:182/190`、`LivestockEventPanel:29`、`WaterChangePanel:35`、`MaintenancePage:89/97`）；`典型功率（W）`→`inputMode:'decimal'`、`周期（天）`→`inputMode:'numeric'`；构建分包生效、零警告 | ✅ 主要项（5 处同类残留见 P2-R2） | 该项无 xfail 标记（代码级核查项） |

**标记清理记录**：4 个 `@pytest.mark.xfail(strict=True)` 已由 QA（测试代码所有者）删除，**只删装饰器，断言一行未改**；`grep -c "pytest.mark.xfail" tests/test_acceptance_qa.py` → **0**。

**断言强度未被削弱**（逐条比对 v1 原断言，仅删除 xfail 装饰器与更新 docstring）：

```python
# D-1
assert creatures, "新账户应有预置演示生物（auth_service 注释承诺）"
assert maintenance, "新账户应有预置维护任务"
assert seeded_readings > 0, "新账户应有 30 天趋势基线（readings 落库）"
# D-2
assert len(rows) == 1, f"唯一约束失效，产生 {len(rows)} 条重复读数"
# D-3
assert result["simulated"] is True
assert result["ok"] is True, f"回退仿真应回 ok=true，实际 {result['message']}"
# D-4
assert meta is None, "API 不应再写 metadata_json"
assert events == 1, "维护加鱼必须写入 typed livestock_events"
assert water_events == 1, "周期换水打卡必须同事务写 water_change_events"
```

### 9.3 新发现 **P1-2：旧库升级可能直接启动失败（归一化撞唯一约束）**

- **严重度**：P1（对存量用户接近 P0——服务起不来；`init_db` 前已 `_backup_database()`，数据可恢复，但需人工修库）
- **位置**：`backend/app/db/init_db.py:40-50` `_normalize_reading_source_device()`（裸 `UPDATE readings SET source_device_id='' WHERE source_device_id IS NULL`）+ `backend/app/services/water_service.py:136` `"source_device_id": None`
- **复现 A（存量库）**：手工建旧库并写入两条「同 key」的 NULL 设备读数（正是修复前 `create_manual` 允许的状态，用户同秒双击补录就会产生）→ 调 `init_db()`
  - 结果：`IntegrityError: UNIQUE constraint failed: readings.owner_id, readings.metric, readings.ts, readings.source, readings.source_device_id` → `init_db` 抛错 → **应用拒绝启动**
  - 无重复行的旧库对照组：`init_db -> OK`，NULL 行全部归一到 `''`（说明归一逻辑本身有效）
- **复现 B（新代码自造）**：新账户 → 两次 `POST /api/water-changes`（`writeReadings:true`、相同 `eventAt`、相同 `phAfter`）→ 落库 2 行 `source_device_id IS NULL` 的 PH 读数 → 再启动一次 `init_db` → **同样启动被阻断**
- **根因**：`_write_readings` 显式写 `None`，绕过 `create_manual` 的 `''` 归一；而归一化是**无去重的全表 UPDATE**，一旦历史存在重复 NULL 行即撞唯一约束，且异常未被降级（`init_db` 设计为「失败拒绝启动」）
- **修法建议**（任一即可，建议 1+2 一起）：
  1. 归一前先去重：`DELETE FROM readings WHERE id NOT IN (SELECT MIN(id) FROM readings GROUP BY owner_id, metric, ts, source, COALESCE(source_device_id,''))`；
  2. `water_service._write_readings` 的 `source_device_id` 改为 `''`；
  3. 归一化失败改为 warning（不阻断启动）并记录待人工处理的重复键数量。
- **回归用例**：缺陷修复后建议补一条「旧库含重复 NULL 读数 → 启动成功且保留 1 行」，我可提供。

### 9.4 遗留 / 新增 P2 清单

| 编号 | 问题 | 位置 | 建议 |
|---|---|---|---|
| P2-R1 | 真实路径失败回执文案误导：有凭证、目标不可达时返回 `ok=false` 但 message=「未知的仿真设备」且 `simulated=true` | `manager.control_device` 回退分支 + `simulation.py:230-247` | 真实路径失败应回「设备不可达/控制失败」，`simulated=false` |
| P2-R2 | 仍有 5 处触摸目标 <44px（与 P2-4 同类，别的页面） | `MetricDefinitionEditor:91(40)/:118(36)`、`TankSettingsCard:53(40)`、`MaintenancePage:116/117(40)` | 统一提到 44px |
| P2-R3 | 前端 `writeReadings?: boolean` 类型存在但从未发送，API 行为与前端契约不一致（且正是 P1-2 的触发点） | `frontend/src/types/waterChange.ts:62` | 要么接上开关并在服务端修好归一，要么删除该字段 |
| P2-R4 | `_normalize_reading_source_device()` 每次启动全表 UPDATE（每账户 1392 行起），无 WHERE 限定 | `init_db.py:46-50` | 加 `WHERE source_device_id IS NULL` 即可（当前等于全表重写） |
| P2-R5 | 维护打卡自动生成的换水事件 `event_at` 固定为 `{done_on}T00:00:00Z`（北京 08:00），与 `done_at` 不一致，时间线会把该事件排到当天早段 | `maintenance_service.py:168` | 用 `log.done_at` |
| P2-R6 | `creatureLink.finalCount` 取自当次事件 count，而非档案累计数；多次加鱼后标签会低报 | `maintenance_service.py:190-197` | 改为读档案当前数量 |

### 9.5 第二轮最终判定（v2 快照，结论已被 §9.6 覆盖）

- **首轮 4 项缺陷：4/4 闭环**（独立复现 + 反向验证通过），断言强度未削弱。
- **必需验收项 22/22 回归通过**：跨账户隔离 12 次按 id 访问全 404；无凭证开关列表空 + 两处 `options.sources:[]`；`SET_LEVEL→"二档"`；`GAUGE→1001`；时间线 30 条倒序归并；健康分排除 SIMULATED（`source=NO_DATA`、`waterTemp` reason「暂无真实水温数据」）；SPA 深链 `/ /aquarium /creatures /reports /login` 全 200 text/html；未登录 `401/6001`。
- **交付结论**：**可演示交付**（功能与首轮缺陷均已闭环）；**不建议直接对存量库升级**——先修 P1-2（旧库归一化撞唯一约束会导致启动失败）。修完 P1-2 并补一条迁移回归用例后，可判「可交付」。
- **路由**：P1-2 → **Engineer**；P2-R1..R6 → Engineer（可排期）；QA 侧无遗留测试缺陷（本轮只清理了自己加的 4 个 xfail 标记）。

> **v3 更新**：以上 P1-2 与 P2-R1..R6 已全部修复并通过复核，最终判定改为「**可交付**」，见 §9.6。

---

## 10. 第三轮回归验收（P1-2 + P2-R1..R6 闭环复核）

> 口径同前：**不采信交付说明**，每项都用独立脚本重建场景；对"修复把错误吞掉"的风险一律加反向验证。

### 10.1 回归总览

| 项 | 结果 |
|---|---|
| 后端全量 `pytest -q` | **94 passed / 0 failed / 0 xfailed**（31.57s） |
| 验收用例文件 | 24 个函数 / **28 个测试项**（新增 D-5、D-6、D-7 三条回归用例锁住本轮修复） |
| 前端 `npm run build` | 零错误、**零警告**（`react 64.44 / index 193.22 / charts 396.03 / mui 429.03 kB`，css 8.48，html 0.83） |
| 触摸目标扫描 | 全仓 `grep minHeight` → **无 <44px**（此前残留 5 处已清零） |
| xfail 标记 | **0**（本轮新增用例全部为普通断言） |

### 10.2 P1-2 闭环（旧库升级不再阻断启动）

| 项 | 内容 |
|---|---|
| 修复位置 | `backend/app/db/init_db.py:40-84` `_normalize_reading_source_device()`：① 先按 `(owner_id, metric, ts, source)` 对 `source_device_id IS NULL` 的重复组去重（保留 `MIN(id)`）再 UPDATE；② 仅在存在 NULL 行时执行（`COUNT(*)... IS NULL` 为 0 直接 return）；③ 整体 try/except 降级为 `logger.warning`，不阻断启动。`backend/app/services/water_service.py:_write_readings()`：`source_device_id` 由 `None` 改 `''`，并在写入前 `find_manual_at` 幂等跳过 |
| 我的独立验证 A（存量库，主要风险） | 手工造旧库：2 条同 key NULL 行（`owner=1, WATER_TEMP, 2026-01-01T00:00:00Z, MANUAL, NULL`）+ 1 条唯一 NULL 行 + 1 条非 NULL 行 → 跑完整 `init_db()` → **`OK`（不抛错）**；结果：该 key **仅剩 1 行且值为 23.5（= MIN(id)）**、`source_device_id=''`、该库 **NULL 行数 0**；另一条 PH 归一为 `''`；**非 NULL 行 `dev-1` 原样保留**（未误改） |
| 我的独立验证 B（对照组） | 无重复、仅有 NULL 行的旧库 → `init_db()` `OK`，NULL 全部归一为 `''` |
| 我的独立验证 C（新代码不再制造该状态） | 新账户两次 `POST /api/water-changes`（`writeReadings:true`、同 `eventAt`、同 `phAfter`）→ 仅 **1 行** PH 读数、`source_device_id=''`、该账户 **NULL 行 0**；随后再跑 `init_db()` → `OK`（修复前此路径会把库带到"下次启动崩溃"的状态） |
| 回归用例 | `test_d05_legacy_duplicate_null_readings_still_boots`（旧库重复 NULL → 启动成功、保留 MIN(id)、NULL 清零）、`test_d06_water_change_write_readings_never_writes_null` |
| 闭环 | ✅ |

### 10.3 P2-R1..R6 闭环

| 编号 | 缺陷 | 修复位置 | 独立验证证据 | 闭环 |
|---|---|---|---|---|
| R1 | 真实路径失败文案误导（原「未知的仿真设备」） | `custom_switch_service.py:285-289` 有凭证分支：`if not result.ok: result.simulated = False; result.message = "设备不可达或控制失败，请检查设备在线状态与网络"` | 保存 LAN 凭证 + 不可达设备 + `externalId=bogus-did` → `ok=false`、**`simulated=false`**、message="设备不可达或控制失败，请检查设备在线状态与网络"（真实失败未被吞；无凭证分支仍 `ok=true/simulated=true`，见 §11.4） | ✅（§11.4 复验） |
| R2 | 另 5 处触摸目标 <44px | `MetricDefinitionEditor:91/118`、`TankSettingsCard:53`、`MaintenancePage:116/117` | 全仓 `minHeight` 扫描：**无 <44px 输出** | ✅ |
| R3 | 前端 `writeReadings` 死字段 | `frontend/src/types/waterChange.ts` 删除 | `grep -rn writeReadings src/` → **无匹配**；后端能力保留且已安全化（见 10.2-C） | ✅ |
| R4 | 归一化每次启动全表重写 | `init_db.py` 加 NULL 存在性判断 + 仅处理 NULL 行 | 代码复核：`null_count == 0` 时直接 `return`；`DELETE`/`UPDATE` 语句均带 `source_device_id IS NULL` 限定 | ✅ |
| R5 | 打卡换水事件 `event_at` 固定 `T00:00:00Z` | `maintenance_service._create_water_event(..., event_at=log.done_at)` | 实测 `log.doneAt=2026-11-28T03:10:45Z` ＝ `water_event.event_at=2026-11-28T03:10:45Z`，**不再是 `T00:00:00Z`** | ✅ |
| R6 | `creatureLink.finalCount` 用当次事件数而非累计 | `maintenance_service._creature_link()` 改查 `Creature.count` | 两次 `ADD_FISH`（2 条、再 1 条）→ `finalCount` 依次 **2 → 3**，与档案 `count=3` 一致（不再低报） | ✅ |
| 回归用例 | — | — | `test_d07_maintenance_event_time_and_final_count` | ✅ |

### 10.4 遗留（均**非阻塞**，不影响交付）

| 编号 | 观察项 | 说明 |
|---|---|---|
| N-4 | ~~有凭证但目标不可达时仍返回 `simulated=true`~~ | **已修复**：有凭证失败分支现在置 `simulated=false`（`custom_switch_service.py:288`），前端 `DevicesPage.tsx:53` 因此会展示真实失败文案而非"演示模式" |
| N-5 | `_write_readings` 的幂等键是 `(metric, event_at)`，与 `find_manual_at` 的字符串精确匹配 | 若同一秒内有两条**不同**换水事件都需要写同一指标，第二条会被跳过（当前 UI 不启用该能力，属设计边界） |

### 10.5 最终判定（v3）

- **首轮 4 项 + 第二轮 1 项 P1 + 6 项 P2 = 共 11 项缺陷，11/11 全部闭环**，每项均有独立复现证据与反向验证。
- **必需验收项 22/22 回归通过**：隔离 12 次按 id 全 404；无凭证开关列表空 + 两处 `options.sources:[]`；`SET_LEVEL→"二档"`；`GAUGE→1001`；时间线倒序归并；健康分排除 SIMULATED（`source=NO_DATA`）；SPA 深链 5 条全 200 `text/html`；未登录 `401/6001`；旧库含重复 NULL 读数可正常启动。
- **交付结论：✅ 可交付**（含存量库升级场景）。`pytest -q` = 94 passed / 0 failed；前端构建零警告；无阻塞缺陷、无 P0/P1 遗留。
- **路由**：无需再改；余下 N-4/N-5 为设计边界，建议记入 README「已知限制」而非缺陷。

---

## 11. P1-2 专项回归（存量库升级链路，发布前唯一阻塞项）

> 目的：验证「老用户把旧库拿来直接升级」这条真实链路。全程用独立临时库，未触碰 `data/smart_aquarium.db`。

### 11.1 构造方式与命令

```bash
cd backend
JWT_SECRET=<32+ 字节> CREDENTIAL_MASTER_KEY=<Fernet key> SMART_AQUARIUM_TESTING=1 DB_PATH=$(mktemp -d)/legacy.db \
  python - <<'PY'
# 1) create_tables() 建出"升级前"的 schema
# 2) 直接插旧数据：两条同 (owner_id,metric,ts,source) 且 source_device_id=NULL 的 readings（模拟老用户同秒双击）
#    + 1 条唯一 NULL 行（应被归一）+ 1 条 device='dev-1' 正常行（应原样）+ 1 条 device='' 正常行
# 3) 调 app.db.init_db.init_db()（= 真实启动路径）两次，校验去重/归一/幂等/正常行保全
PY
```

### 11.2 A 存量库升级：关键输出（全部为实测）

| 步骤 | 输出 | 结论 |
|---|---|---|
| A1 升级前状态 | `总行数=5，NULL行=3`（其中 2 条为同 key 重复：`WATER_TEMP / 2026-01-01T00:00:00Z / MANUAL / NULL`） | 复刻了修复前的脏状态 |
| A2 首次 `init_db()` | **`OK`**（修复前此处 `IntegrityError: UNIQUE constraint failed: readings...` → 拒绝启动） | ✅ 启动成功 |
| A3 数据校验 | 该重复键 `(条数, ids) = (1, '1')` → **仅剩 1 行且为最小 id**；**全表 NULL = 0**；总行数 5→4；正常行 `[('PH', 6.6, ''), ('TDS', 44.0, 'dev-1'), ('PH', 6.7, '')]` **未误删** | ✅ 去重/归一/保全均正确 |
| A4 再次 `init_db()` | **`OK`**；总行数 `4→4`；NULL 仍 0 | ✅ 幂等，不重复删 |
| A6 同键「NULL + `''` 并存」（工程师收窄后的 `COALESCE` 去重） | 升级前 `[(1, 23.1, ''), (2, 23.9, NULL)]` → `init_db() OK` → 启动后 `[(1, 23.1, '')]`、NULL=0（保留 MIN(id)，未撞 `uq_reading`） | ✅ 覆盖了原实现漏网的情形 |
| A5 归一化失败降级 | 用触发器强制 UPDATE 失败（`RAISE(ABORT,'模拟归一化写入失败')`）→ `init_db()` **`OK`**，残留 NULL=1（降级保留），日志：`readings.source_device_id 归一失败，已跳过（不影响启动，待人工处理）：(sqlite3.IntegrityError) ...` | ✅ 异常被捕获并降级为 warning，**服务仍启动** |

> 实现备注：最终版去重键为 `COALESCE(source_device_id,'')`（`init_db.py:70-77`），同时覆盖「NULL 与 '' 并存」这一会让 UPDATE 撞唯一约束的情形；因此正常路径下不会再有 IntegrityError，A5 的降级分支属兜底（已用触发器证明有效）。

### 11.3 B 新代码不再制造该状态

- API 实测：新账户两次 `POST /api/water-changes`（`writeReadings:true`、同 `eventAt=2026-11-28T00:00:00Z`、同 `phAfter=6.8`）→ `201/201`；结果 `PH 行 = [(2785, 6.8, '')]`（**仅 1 行、device 为空串**）、该账户 `NULL 行 = 0`；随后再跑 `init_db()` → `OK`。
- 全库检索写入点：`grep -rn "source_device_id.*None" backend/app` 命中项均**不是 readings 入库路径**——`cloud.py:186` 与 `simulation.py` 是内存 `Reading` 对象，`reading_service.py:67` 是**响应序列化**（把 `''` 输出成 `sourceDeviceId:null`，前端语义正确），`binding_seed.py` 属 `metric_bindings` 表（无该唯一约束问题）。入库路径 `create_manual` / `bulk_upsert` / `_write_readings` 三处均为 `''`。

### 11.4 C 六项 P2 复核（读样式/实测，不采信说明）

| 项 | 实测证据 | 结论 |
|---|---|---|
| R1 | 有凭证 + 不可达设备 → `ok=false`、**`simulated=false`**、`msg="设备不可达或控制失败，请检查设备在线状态与网络"`；响应中**无**「未知的仿真设备」。无凭证分支仍 `ok=true / simulated=true / "演示模式：已模拟执行…"`（设计契约）。前端 `DevicesPage.tsx:52-55` 按 `result.simulated` 分支，现在会展示真实失败文案 | ✅ 双分支语义均正确 |
| R2 | 逐行读内联样式：`MetricDefinitionEditor:91 → 44`、`:118 → minWidth 44 / minHeight 44`、`TankSettingsCard:53 → 44`、`MaintenancePage:116/117 → 44`；全仓 `minHeight` 扫描无 <44 项 | ✅ |
| R3 | `grep -rn writeReadings frontend/src` → 无匹配（`types/waterChange.ts` 已删该字段）；后端能力保留且已安全化 | ✅ |
| R5 | `log.doneAt = 2026-11-28T03:16:16Z` ＝ `water_event.event_at`（同值，非 `T00:00:00Z`） | ✅ |
| R6 | 两次 `ADD_FISH`（2、再 1）→ `finalCount` **2 → 3** ＝ 档案 `count=3` | ✅ |
| R4 | `null_count==0` 提前 return；DELETE/UPDATE 均带 `source_device_id IS NULL` / `COALESCE` 限定 | ✅ |

### 11.5 D 全量回归

| 项 | 结果 |
|---|---|
| `cd backend && python -m pytest -q` | **94 passed / 0 failed / 0 xfailed**（34.33s） |
| `cd frontend && npm run build` | **零错误零警告**（`react 64.44 / index 193.26 / charts 396.03 / mui 429.03 kB`，css 8.48，html 0.83） |
| 跨账户隔离 | B 对 A 资源按 id 的 12 次 GET/PUT/DELETE/command 全 **404 / 2001** ✔ |
| 无凭证隐藏 | `custom-switches` `items:[]`；`custom-switches/options` 与 `metric-bindings/options` 均 `sources:[]` ✔ |
| 档位/量表 | `SET_LEVEL 2` → `levelLabel="二档"`；`GAUGE` 控制 → `400 / 1001` ✔ |
| 时间线 | 30 条倒序归并，含 livestock/water ✔ |
| 健康分 | 仅 SIMULATED 时 `score` 与 `source=NO_DATA` 不变（不参与扣分）✔ |
| SPA 深链 | `/ /aquarium /creatures /reports /login` 全 **200 text/html** ✔ |
| 未登录 | `/api/creatures` → **401 / 6001** ✔ |

### 11.6 最终二分判定

| 场景 | 判定 | 依据 |
|---|---|---|
| **全新部署**（空库/空 .env） | **✅ 可交付** | 22/22 必需验收项通过；94 passed；构建零警告；无 P0/P1 |
| **存量库升级**（旧库原地升级） | **✅ 可交付** | §11.2 A1–A5 全绿：含重复 NULL 的旧库可正常启动、去重保留 MIN(id)、NULL 清零、正常行不丢、二次启动幂等、归一失败仅告警不阻断；§11.3 新代码不再制造该状态 |

**累计缺陷闭环：11/11**（首轮 4 项 + 第二轮 1 项 P1 + 6 项 P2），本轮无需再返工。

**遗留（非阻塞，建议写入 README「已知限制」）**
1. 归一化去重采用「保留 MIN(id)、丢弃同键后来行」策略：极端情况下（同键既有 `NULL` 行又有 `''` 行）会丢失一条重复读数——这是为了让唯一约束成立的必要取舍，建议在升级说明中提示「升级前请先备份（系统已自动备份 `backup_pre_*.db`）」。
2. `_write_readings` 幂等键为 `(metric, event_at)` 字符串精确匹配，同一秒内两条**不同**换水事件都要写同一指标时第二条会被跳过（当前前端不发送 `writeReadings`，属设计边界）。

### 11.7 测试质量观察（不影响产品判定）

| 项 | 说明 | 影响 / 建议 |
|---|---|---|
| ~~工程师新增用例 `test_normalize_dedupes_duplicate_null_readings` 非隔离安全~~ | **已修复并复验**：签名改为 `(client: TestClient)`；`pytest tests/test_domain_events.py -k "dedupes_duplicate_null or write_readings_no_null"` → **2 passed**（连跑两次），修复前单独跑为 `no such table: readings`；该文件全量 16 passed | ✅ 已闭环（测试卫生，不影响产品） |
| 我方 `test_b13_spa_fallback` 依赖 `frontend/dist` | 已加保护：dist 缺失时 `pytest.skip`（不再误报失败）；CI `ci.yml:29-36` 已是「先 `npm run build` 再 `pytest`」，与保护一致 | 已处理 |
| B13 在 dist 重构窗口可能瞬时 404 | 构建替换 `dist/assets/*` 的瞬间，旧 html 引用的 hash 文件可能短暂缺失 | 不建议在构建并行时跑 E2E；CI 为串行，无风险 |
| CI 前置构建已确认 | `.github/workflows/ci.yml` 的 `backend-test` 任务在 pytest 前执行 `npm ci && npm run build`（第 29-36 行），与 B13 的 dist 依赖一致 | ✅ 无风险 |
