# 智慧鱼缸系统 · 系统架构设计（ARCHITECTURE v1.0）

> ⚠️ **基线文档**：本文是初始架构基线。最终设计以三份增量文档为准且冲突时优先：
> `docs/MULTIUSER_DESIGN.md`（多账户注册/owner_id 隔离/每账户加密凭证）、
> `docs/METRIC_BINDING_DESIGN.md` v1.2（指标绑定/寿命/新鲜度/配置驱动）、
> `docs/DEVICE_SWITCH_DESIGN.md` v1.2（档位/量表/无凭证隐藏设备）。
> 特别注意：基线中「owner_id=1 单用户」「凭证只写项目根 .env」「无凭证仿真占位开关」已被后续文档覆盖。

> 架构师：高见远（Gao）· 依据：PM 许清楚《智慧鱼缸系统 PRD v1.0》
> 项目根目录：`C:/Users/Rainy/WorkBuddy/鱼缸/smart-aquarium/`（全新独立项目，不复用 fish-tank-saas 代码）
> 语言：简体中文 · 交付形态：前端 + 后端 + 米家真实接入 + 仿真降级，本地一键启动

---

## Part A · 系统设计

### 1. 实现方案与框架选型

#### 1.1 核心技术难点与对策

| 难点 | 对策 |
|---|---|
| **凭证缺失必须开箱即用**（最高优先级 P0/R-P0-07） | `DataSourceManager` 统一接管所有数据源；空 `.env` 时 `auto` 模式探测全部来源均为 UNAVAILABLE，自动落到 `SimulationSource`；前端通过 `/api/status` 的 `is_simulation` 常驻显示「演示模式 · 仿真数据」徽标；仿真数据确定性生成且不触发伪告警 |
| **第三方库可能未安装/版本不符** | 云端与局域网适配器全部采用**可选导入**（模块顶层 `try: import ... except ImportError:` 置 `_AVAILABLE=False`），缺库时该源 `health()==UNAVAILABLE` 并给出脱敏原因，进程照常启动；真实依赖放入独立 `requirements-optional.txt` |
| **真实源中途失效 30 秒内降级** | 后台 `SourceProbeWorker` 每 10s 轻量探活（超时 ≤5s）；连续 2 次失败即切换仿真并写状态事件；前端每 15s 轮询 `/api/status` 同步徽标；最坏 10+5+10+5=30s 内完成 |
| **凭证不能入库/入日志/下发前端** | 凭证只存项目根 `.env`（`PUT /api/datasource/credentials` 服务端写入，权限 0600）；API 只返回“已配置/未配置”与脱敏尾号；`utils/redact.py` 统一脱敏；`logging` 过滤器禁止含 token 字段 |
| **「高级好看」的编辑风 UI** | Design Token → CSS 变量 → Tailwind theme → MUI createTheme 三层同源；衬线标题 + 编号区块 + 细线 + 克制留白；图表用 Recharts（`ReferenceArea` 画 23–24°C 目标带） |
| **单用户 + 后续多用户扩展** | 所有业务表预留 `owner_id INTEGER DEFAULT 1`，仓储层统一注入 `owner_id=1` 过滤条件，API 不接收 owner_id |
| **重启后数据保留** | SQLite 文件放 `data/smart_aquarium.db`，Alembic 不引入（v1 用 `Base.metadata.create_all` + 幂等 seed），已在 `.gitignore` |

#### 1.2 技术栈确认（沿用 PM 建议，两处收敛）

**前端**：Vite 5 + React 18 + TypeScript 5 + Tailwind CSS 3 + MUI 5 + Recharts 2 + zustand + axios + react-router-dom + dayjs。

- **图表选 Recharts 而非 ECharts**：本系统图表是 3 条折线 + 一个目标区间 + tooltip，Recharts 的 `ReferenceArea` / `ResponsiveContainer` 用纯 React 声明式实现，无额外命令式实例管理，包体更小，主题 token 直接透传；ECharts 留作后续大数据量备选。
- **MUI 只做组件底座**（Dialog / TextField / Button / Tooltip / Snackbar / Tabs），视觉由 `theme/muiTheme.ts` 全面覆盖，避免 MUI 默认圆角与阴影破坏编辑风。
- **zustand** 只管全局状态（数据源状态、主题、toast），页面数据用 React Query 风格的轻量 `useApi` hook + 组件本地 state，不引入 React Query 以免过度设计。

**后端**：Python 3.11 + FastAPI + Pydantic v2 + SQLAlchemy 2.0 + SQLite（stdlib sqlite3 驱动）+ uvicorn + httpx。

- 分层：`api（路由/DTO 校验） → services（业务编排/告警判定） → repositories（SQLAlchemy 数据访问） → models（ORM）`；`datasources（适配器）` 与 `services` 并列，`DataSourceManager` 作为唯一出口。
- 静态资源：FastAPI 挂载 `frontend/dist` 到 `/`，非 API 路径回退 `index.html`（SPA），实现**单进程一键启动**；开发态 Vite 5173 用 proxy 转发 `/api` 到 8000。
- 不引入 Redis / Celery / Alembic：单用户本地部署，用进程内 `asyncio` 后台探活任务即可。

#### 1.3 架构模式

前端：分层组件化（页面 → 功能组件 → 通用组件）+ 状态分层（全局 zustand / 局部 state）。
后端：分层架构 + 端口适配器（Hexagonal 轻量版）——`DataSource` Protocol 是端口，四个实现是适配器，`DataSourceManager` 是组合根。

---

### 2. 完整文件列表（相对项目根目录 `smart-aquarium/`）

> 工程师请按此清单一次性创建；`—` 后为文件职责。所有目录在写入文件时自动创建。

#### 2.1 根级配置与文档

| 文件 | 职责 |
|---|---|
| `README.md` | 中文档：一键启动、空 .env 演示、真实凭证配置、目录说明、常见问题 |
| `.gitignore` | 忽略 `.env`、`.env.local`、`data/*.db*`、`node_modules/`、`dist/`、`.venv/`、`__pycache__/`、`*.log` |
| `.env.example` | 全部环境变量样例（凭证留空占位、附注释说明四种模式与真实接入项） |
| `start.bat` | Windows 一键启动：检查依赖 → 缺失时构建前端 → 启动 uvicorn 127.0.0.1:8000 → 打开浏览器 |
| `start.sh` | macOS/Linux 同等功能的一键启动脚本 |
| `data/.gitkeep` | 占位保证数据目录存在（实际 `.db` 运行时生成且被忽略） |
| `docs/PRD.md` | 已存在：产品需求文档（只读） |
| `docs/ARCHITECTURE.md` | 本文档：系统架构设计与任务分解 |
| `docs/system_design.md` | 本文档副本（团队规范要求的统一入口） |
| `docs/class-diagram.mermaid` | 类图源文件 |
| `docs/sequence-diagram.mermaid` | 时序图源文件 |
| `docs/API.md` | REST API 参考（由本文第 3.4 节展开，含请求/响应示例） |
| `docs/DEPLOYMENT.md` | 部署与安全说明（IoT VLAN、.env 权限、真实接入检查清单） |

#### 2.2 后端 `backend/`

| 文件 | 职责 |
|---|---|
| `backend/requirements.txt` | 后端必装依赖（FastAPI/SQLAlchemy/Pydantic/uvicorn/httpx 等） |
| `backend/requirements-optional.txt` | 真实接入可选依赖（`mijiaAPI`、`python-miio`），未安装自动降级 |
| `backend/requirements-dev.txt` | pytest 等开发测试依赖 |
| `backend/app/__init__.py` | 包标识，导出 `__version__` |
| `backend/app/main.py` | FastAPI 应用工厂：lifespan（建表+seed+探活任务）、CORS、异常处理器、静态资源挂载、路由注册 |
| `backend/app/config.py` | `pydantic-settings` 配置：DB_PATH、DATA_SOURCE_MODE、探活参数、凭证读取、`.env` 重载与写入 |
| `backend/app/utils/__init__.py` | 工具包标识 |
| `backend/app/utils/timeutil.py` | UTC/本地时间互转、自然日边界、ISO8601 序列化 |
| `backend/app/utils/redact.py` | 凭证脱敏、异常信息清洗（禁止输出 token/IP 全值） |
| `backend/app/db/__init__.py` | 数据库包标识 |
| `backend/app/db/base.py` | `DeclarativeBase`、engine、SessionLocal、`get_db()` 依赖、`Base.metadata.create_all` |
| `backend/app/db/init_db.py` | 幂等初始化：建表 + 调用 seed 写入预置画像数据 |
| `backend/app/models/__init__.py` | 导出所有 ORM 模型与枚举 |
| `backend/app/models/enums.py` | 全部业务枚举（SourceKind/MetricType/DataQuality/ CreatureStatus 等） |
| `backend/app/models/creature.py` | `creatures` 表 ORM（鱼/虾/水草统一档案） |
| `backend/app/models/maintenance.py` | `maintenance_tasks` + `maintenance_logs` 表 ORM |
| `backend/app/models/reading.py` | `readings` 表 ORM（水质/温度/功率记录） |
| `backend/app/models/device.py` | `devices` 表 ORM（设备别名与元数据，不含凭证） |
| `backend/app/models/setting.py` | `app_settings` 表 ORM（告警阈值、场景 ID 等键值配置） |
| `backend/app/schemas/__init__.py` | 导出所有 Pydantic DTO |
| `backend/app/schemas/common.py` | `APIResponse[T]` 统一信封、分页/错误码、camelCase alias 配置基类 |
| `backend/app/schemas/creature.py` | 生物档案 CRUD 请求/响应 DTO 与统计 DTO |
| `backend/app/schemas/maintenance.py` | 维护任务 DTO、打卡请求/响应、今日待办 DTO |
| `backend/app/schemas/reading.py` | 水质记录 DTO、趋势查询参数、目标带 DTO |
| `backend/app/schemas/device.py` | 设备 DTO、控制命令请求/响应、耗电点 DTO |
| `backend/app/schemas/datasource.py` | 数据源状态/能力/测试结果/模式切换/凭证保存 DTO（无明文字段回显） |
| `backend/app/schemas/dashboard.py` | 仪表盘聚合响应 DTO（指标、趋势、待办、设备、告警、来源） |
| `backend/app/schemas/setting.py` | 设置读写 DTO |
| `backend/app/repositories/__init__.py` | 仓储包标识 |
| `backend/app/repositories/base.py` | `BaseRepository[T]`：统一 `owner_id=1` 过滤、通用 CRUD、事务封装 |
| `backend/app/repositories/creature_repo.py` | 生物档案查询与统计聚合 |
| `backend/app/repositories/maintenance_repo.py` | 任务与打卡日志查询、到期计算查询 |
| `backend/app/repositories/reading_repo.py` | 按 metric/时间范围/来源查询、批量写入仿真数据、去重 |
| `backend/app/repositories/device_repo.py` | 设备元数据增删改查与 last_seen 更新 |
| `backend/app/repositories/setting_repo.py` | 键值配置读写与默认值兜底 |
| `backend/app/services/__init__.py` | 服务包标识 |
| `backend/app/services/seed_service.py` | 幂等预置：10 条鱼 + 莫斯等水草、4 条维护任务、30 天仿真记录 |
| `backend/app/services/creature_service.py` | 生物档案业务逻辑与统计 |
| `backend/app/services/maintenance_service.py` | 到期计算、打卡顺延下次日期、日志留痕 |
| `backend/app/services/reading_service.py` | 多来源记录合并（REAL/SIMULATED/MANUAL 同图）、最新值、手动录入 |
| `backend/app/services/dashboard_service.py` | 单接口聚合仪表盘全部数据，计算告警提示 |
| `backend/app/services/device_service.py` | 设备列表聚合、控制下发、场景触发、耗电查询 |
| `backend/app/services/alert_service.py` | 阈值判定（水温 <20/>30、功率 <5W 持续 3 分钟）、告警文案 |
| `backend/app/services/export_service.py` | JSON/CSV 备份导出（含版本号与导出时间，P1） |
| `backend/app/datasources/__init__.py` | 数据源包标识，导出注册表构建函数 |
| `backend/app/datasources/base.py` | `DataSource` Protocol + `Reading/Device/CommandResult/HealthStatus/SourceCapabilities/EnergyPoint` 数据类 + 自定义异常 |
| `backend/app/datasources/manager.py` | `DataSourceManager` 策略路由、探活、连续失败降级、状态事件、凭证热重载 |
| `backend/app/datasources/cloud.py` | `MijiaCloudSource`：mijiaAPI 可选导入、属性读写/场景/耗电统计映射 |
| `backend/app/datasources/lan.py` | `MijiaMiIOSource`：python-miio 可选导入、IP+token 直连插座/传感器、超时处理 |
| `backend/app/datasources/manual.py` | `ManualSource`：从 SQLite 读取用户手动录入的水质记录 |
| `backend/app/datasources/simulation.py` | `SimulationSource`：固定种子生成 30 天连续曲线与设备状态，永不触发告警 |
| `backend/app/api/__init__.py` | API 包标识 |
| `backend/app/api/deps.py` | `get_db`、`get_manager`、`get_settings` 等 FastAPI 依赖注入 |
| `backend/app/api/router.py` | 汇总所有子路由并挂到 `/api` 前缀 |
| `backend/app/api/health.py` | `GET /api/health`（特殊：裸返回 `{"ok": true}`） |
| `backend/app/api/dashboard.py` | 仪表盘聚合接口 |
| `backend/app/api/creatures.py` | 生物档案 CRUD |
| `backend/app/api/maintenance.py` | 维护任务 CRUD + 打卡 |
| `backend/app/api/readings.py` | 水质记录查询/录入/删除 |
| `backend/app/api/devices.py` | 设备列表/控制/场景/耗电 |
| `backend/app/api/datasource.py` | 数据源状态、测试连接、模式切换、凭证写入、手动刷新 |
| `backend/app/api/settings.py` | 设置读写、告警阈值、场景 ID |
| `backend/app/api/export.py` | 数据导出（P1） |
| `backend/app/middleware/__init__.py` | 中间件包标识 |
| `backend/app/middleware/errors.py` | 全局异常处理器：统一错误信封、状态码映射、敏感信息过滤 |
| `backend/tests/__init__.py` | 测试包标识 |
| `backend/tests/conftest.py` | 测试夹具：临时 SQLite、TestClient、清空环境变量 |
| `backend/tests/test_health.py` | 健康检查与静态资源回归 |
| `backend/tests/test_crud_api.py` | 生物/维护/水质 CRUD 与持久化测试 |
| `backend/tests/test_datasource_manager.py` | 空凭证降级、失效降级、指定模式锁定、可选库缺失不崩溃 |

#### 2.3 前端 `frontend/`

| 文件 | 职责 |
|---|---|
| `frontend/package.json` | 前端依赖与 `dev/build/preview/test` 脚本 |
| `frontend/index.html` | HTML 入口，中文 lang、标题、字体栈预置 |
| `frontend/vite.config.ts` | Vite 配置：`/api` proxy 到 8000、构建输出 `dist` |
| `frontend/tsconfig.json` | TS 编译配置（strict、路径别名 `@/*`） |
| `frontend/tsconfig.node.json` | Vite 配置文件的 TS 编译配置 |
| `frontend/tailwind.config.ts` | Tailwind theme 映射 design token 到 CSS 变量 |
| `frontend/postcss.config.js` | PostCSS 插件（tailwindcss + autoprefixer） |
| `frontend/.env.example` | `VITE_API_BASE_URL=/api`、`VITE_STATUS_POLL_MS=15000` 样例 |
| `frontend/public/favicon.svg` | 极简暖金线条鱼形图标 |
| `frontend/src/main.tsx` | React 挂载入口：MUI ThemeProvider + CSS 变量 + Router |
| `frontend/src/App.tsx` | 应用根：路由出口、全局 toast 容器、主题初始化 |
| `frontend/src/index.css` | Tailwind 指令 + `:root` design token + 全局滚动条/字体/tabular-nums |
| `frontend/src/types/api.ts` | `ApiResponse<T>`、错误码、分页等通用类型 |
| `frontend/src/types/creature.ts` | 生物档案类型与枚举 |
| `frontend/src/types/maintenance.ts` | 维护任务、打卡、统计类型 |
| `frontend/src/types/reading.ts` | 指标类型、Reading、趋势查询与目标带类型 |
| `frontend/src/types/device.ts` | 设备、命令、耗电类型 |
| `frontend/src/types/datasource.ts` | 数据源状态/能力/测试结果/模式类型 |
| `frontend/src/types/dashboard.ts` | 仪表盘聚合类型 |
| `frontend/src/api/client.ts` | axios 实例：baseURL、超时、信封拆包、统一错误 toast |
| `frontend/src/api/creatures.ts` | 生物档案 API 封装 |
| `frontend/src/api/maintenance.ts` | 维护任务 API 封装 |
| `frontend/src/api/readings.ts` | 水质记录 API 封装 |
| `frontend/src/api/devices.ts` | 设备/场景 API 封装 |
| `frontend/src/api/datasource.ts` | 数据源状态/测试/凭证/模式 API 封装 |
| `frontend/src/api/dashboard.ts` | 仪表盘聚合 API 封装 |
| `frontend/src/api/settings.ts` | 设置 API 封装（P1） |
| `frontend/src/store/useAppStore.ts` | zustand：sourceStatus、isSimulation、theme、toasts、轮询动作 |
| `frontend/src/hooks/useApi.ts` | 通用请求 hook：loading/error/data/refetch |
| `frontend/src/hooks/usePolling.ts` | 定时轮询 hook（数据源状态 15s） |
| `frontend/src/hooks/useMediaQuery.ts` | 断点判断（1280/768） |
| `frontend/src/theme/tokens.ts` | TS 版 design token 常量，供图表与 MUI 主题引用 |
| `frontend/src/theme/muiTheme.ts` | MUI createTheme：调色板/字体/Paper/Button/Dialog 样式覆盖 |
| `frontend/src/router/index.tsx` | react-router-dom 路由表与 AppShell 布局嵌套 |
| `frontend/src/components/layout/AppShell.tsx` | 三栏/两栏/单栏自适应骨架布局 |
| `frontend/src/components/layout/TopBar.tsx` | 顶栏：产品名、页面标题、SourceBadge、主题切换（P1） |
| `frontend/src/components/layout/SideNav.tsx` | 左侧编号式导航（01–06），窄屏收窄为图标栏 |
| `frontend/src/components/layout/BottomTabBar.tsx` | <768px 底部标签栏 |
| `frontend/src/components/layout/SectionHeading.tsx` | `01 / 今日概览` 编号区块标题 + 细线 |
| `frontend/src/components/layout/SourceBadge.tsx` | 「演示模式 · 仿真数据」暖金徽标 / 「米家云端 · 实时」绿徽标 |
| `frontend/src/components/common/Panel.tsx` | 1px 细边框、4–6px 圆角的面板容器 |
| `frontend/src/components/common/StatCard.tsx` | 指标卡（大数字、单位、目标带、来源标注） |
| `frontend/src/components/common/StatusDot.tsx` | 在线/离线/降级状态点 |
| `frontend/src/components/common/EmptyState.tsx` | 空数据占位 |
| `frontend/src/components/common/Loading.tsx` | 细线骨架屏 |
| `frontend/src/components/common/ConfirmDialog.tsx` | 二次确认对话框（设备开关/删除） |
| `frontend/src/components/common/Toast.tsx` | 成功/失败结果反馈 Snackbar |
| `frontend/src/components/charts/TrendChart.tsx` | Recharts 折线图：7/30/90 切换、多指标、23–24°C ReferenceArea、tooltip |
| `frontend/src/components/charts/EnergyChart.tsx` | 近 7 日耗电柱状图（P1） |
| `frontend/src/components/creature/CreatureTable.tsx` | 生物档案表格与顶部统计条 |
| `frontend/src/components/creature/CreatureFormDialog.tsx` | 生物新增/编辑表单弹窗 |
| `frontend/src/components/maintenance/MaintenanceList.tsx` | 维护任务列表、到期高亮、一键打卡按钮 |
| `frontend/src/components/maintenance/MaintenanceFormDialog.tsx` | 维护任务新增/编辑表单弹窗 |
| `frontend/src/components/maintenance/TodayTasks.tsx` | 右侧栏今日待办聚合组件 |
| `frontend/src/components/device/DeviceCard.tsx` | 设备卡片：属性、在线状态、开关（演示标注）、确认 |
| `frontend/src/components/device/DeviceGrid.tsx` | 设备卡片网格 |
| `frontend/src/components/device/SceneLauncher.tsx` | 场景快捷触发入口（P1） |
| `frontend/src/components/datasource/SourceStatusList.tsx` | 四种数据源状态列表 |
| `frontend/src/components/datasource/CredentialForm.tsx` | 凭证表单（只写不回显，展示脱敏占位） |
| `frontend/src/components/datasource/TestConnectionButton.tsx` | 测试连接按钮与脱敏结果展示 |
| `frontend/src/pages/DashboardPage.tsx` | 01 仪表盘总览（默认页） |
| `frontend/src/pages/AquariumPage.tsx` | 02 鱼缸详情（目标带、画像摘要、耗电，P1 增强） |
| `frontend/src/pages/CreaturesPage.tsx` | 03 生物档案 CRUD 页 |
| `frontend/src/pages/MaintenancePage.tsx` | 04 维护中心页 |
| `frontend/src/pages/DevicesPage.tsx` | 05 设备控制页 |
| `frontend/src/pages/DataSourcePage.tsx` | 06 数据源设置页 |
| `frontend/src/utils/format.ts` | 数值/单位/来源文案格式化 |
| `frontend/src/utils/date.ts` | dayjs 日期格式化、自然日边界 |

---

### 3. 数据结构和接口

#### 3.1 数据库表设计（SQLite，SQLAlchemy 2.0）

> 通用约定：所有表含 `owner_id INTEGER NOT NULL DEFAULT 1`；主键 `id INTEGER PRIMARY KEY AUTOINCREMENT`；`created_at` / `updated_at` 为 ISO8601 UTC 字符串 `TEXT(32)`；日期字段为 `TEXT` 存 `YYYY-MM-DD`（Asia/Shanghai 自然日）。

**表 `creatures`（生物档案，R-P0-03）**

| 字段 | 类型 | 约束/说明 |
|---|---|---|
| id | INTEGER | PK, AUTOINCREMENT |
| owner_id | INTEGER | NOT NULL DEFAULT 1 |
| name | VARCHAR(80) | NOT NULL，品种名（宝莲灯/莫斯…） |
| category | VARCHAR(16) | NOT NULL DEFAULT 'FISH'；FISH/PLANT/SHRIMP/SNAIL/OTHER |
| count | INTEGER | NOT NULL DEFAULT 1，CHECK(count >= 0) |
| added_on | TEXT(10) | NOT NULL，入缸日期 YYYY-MM-DD |
| status | VARCHAR(16) | NOT NULL DEFAULT 'ACTIVE'；ACTIVE/SICK/REMOVED/DEAD |
| note | TEXT | NULL |
| unit_price | NUMERIC(10,2) | NULL，可选单价 |
| created_at / updated_at | TEXT(32) | NOT NULL |

索引：`idx_creatures_owner_status(owner_id,status)`、`idx_creatures_owner_category(owner_id,category)`。

**表 `maintenance_tasks`（维护任务，R-P0-04）**

| 字段 | 类型 | 约束/说明 |
|---|---|---|
| id | INTEGER | PK |
| owner_id | INTEGER | NOT NULL DEFAULT 1 |
| title | VARCHAR(120) | NOT NULL |
| type | VARCHAR(32) | NOT NULL；FILTER_COTTON/PRE_FILTER/MAIN_MEDIA/WATER_CHANGE/FERTILIZE/OTHER |
| last_done_on | TEXT(10) | NULL |
| interval_days | INTEGER | NOT NULL CHECK(>0)，周期天数 |
| next_due_on | TEXT(10) | NOT NULL，下次到期日 |
| status | VARCHAR(16) | NOT NULL DEFAULT 'PENDING'；PENDING/DONE/OVERDUE（OVERDUE 由日期派生并同步刷新） |
| note | TEXT | NULL |
| created_at / updated_at | TEXT(32) | NOT NULL |

索引：`idx_maint_owner_due(owner_id,next_due_on)`。

**表 `maintenance_logs`（打卡留痕）**

| 字段 | 类型 | 约束/说明 |
|---|---|---|
| id | INTEGER | PK |
| owner_id | INTEGER | NOT NULL DEFAULT 1 |
| task_id | INTEGER | NOT NULL FK → maintenance_tasks.id ON DELETE CASCADE |
| done_on | TEXT(10) | NOT NULL，执行日期 |
| done_at | TEXT(32) | NOT NULL，打卡时间戳 |
| previous_due_on | TEXT(10) | NULL |
| next_due_on | TEXT(10) | NOT NULL，本次计算出的下次日期 |
| note | TEXT | NULL |
| created_at | TEXT(32) | NOT NULL |

索引：`idx_maint_logs_task(task_id,done_on)`。

**表 `readings`（水质/温度/功率记录，R-P0-02/07）**

| 字段 | 类型 | 约束/说明 |
|---|---|---|
| id | INTEGER | PK |
| owner_id | INTEGER | NOT NULL DEFAULT 1 |
| metric | VARCHAR(24) | NOT NULL；WATER_TEMP/AIR_TEMP/HUMIDITY/PH/TDS/POWER_W/ENERGY_KWH |
| value | REAL | NOT NULL |
| unit | VARCHAR(16) | NOT NULL；°C/W/kWh/ppm/% |
| source | VARCHAR(16) | NOT NULL；CLOUD/LAN/MANUAL/SIMULATION |
| source_device_id | VARCHAR(80) | NULL |
| quality | VARCHAR(16) | NOT NULL；REAL/SIMULATED/MANUAL |
| ts | TEXT(32) | NOT NULL，ISO8601 UTC（带 Z） |
| note | TEXT | NULL |
| created_at | TEXT(32) | NOT NULL |

唯一约束：`uq_reading(owner_id,metric,ts,source,source_device_id)`（防重复注入）；索引：`idx_readings_metric_ts(owner_id,metric,ts)`。

**表 `devices`（设备元数据，绝不存凭证，R-P0-11）**

| 字段 | 类型 | 约束/说明 |
|---|---|---|
| id | INTEGER | PK |
| owner_id | INTEGER | NOT NULL DEFAULT 1 |
| external_id | VARCHAR(120) | NOT NULL，米家 did 或 LAN 设备标识 |
| name | VARCHAR(80) | NOT NULL，中文展示名 |
| type | VARCHAR(24) | NOT NULL；SMART_PLUG/THERMOMETER/FAN/LIGHT/FILTER |
| source_kind | VARCHAR(16) | NOT NULL；CLOUD/LAN/SIMULATION |
| config_ref | VARCHAR(64) | NULL，**仅存环境变量引用名（如 LAN_DEV_1），不存 IP/token** |
| enabled | BOOLEAN | NOT NULL DEFAULT 1 |
| capabilities_json | TEXT | NULL，JSON 数组 |
| last_seen_at | TEXT(32) | NULL |
| created_at / updated_at | TEXT(32) | NOT NULL |

唯一约束：`uq_device(owner_id,source_kind,external_id)`。

**表 `app_settings`（键值配置，P1）**

| 字段 | 类型 | 约束/说明 |
|---|---|---|
| id | INTEGER | PK |
| owner_id | INTEGER | NOT NULL DEFAULT 1 |
| key | VARCHAR(80) | NOT NULL；如 `alert_rules`、`scene_ids`、`target_temp_band` |
| value_json | TEXT | NOT NULL，JSON 值 |
| updated_at | TEXT(32) | NOT NULL |

唯一约束：`uq_setting(owner_id,key)`。默认值由 `setting_repo.get(key, default)` 兜底，无需预置行。

**关系**：`maintenance_tasks 1 ──< maintenance_logs`；`readings / creatures / devices / app_settings` 彼此独立，仅共享 `owner_id` 逻辑分区。

#### 3.2 核心枚举与枚举值

```text
SourceMode      = AUTO | CLOUD | LAN | MANUAL | SIMULATION
SourceKind      = CLOUD | LAN | MANUAL | SIMULATION
SourceHealth    = OK | DEGRADED | UNAVAILABLE
MetricType      = WATER_TEMP | AIR_TEMP | HUMIDITY | PH | TDS | POWER_W | ENERGY_KWH
DataQuality     = REAL | SIMULATED | MANUAL
CreatureCategory= FISH | PLANT | SHRIMP | SNAIL | OTHER
CreatureStatus  = ACTIVE | SICK | REMOVED | DEAD
MaintenanceType = FILTER_COTTON | PRE_FILTER | MAIN_MEDIA | WATER_CHANGE | FERTILIZE | OTHER
MaintenanceStatus = PENDING | DONE | OVERDUE
DeviceType      = SMART_PLUG | THERMOMETER | FAN | LIGHT | FILTER
DeviceCommand   = ON | OFF
```

#### 3.3 类图（Mermaid classDiagram）

```mermaid
classDiagram
    direction TB

    class SourceKind {
        <<enumeration>>
        CLOUD
        LAN
        MANUAL
        SIMULATION
    }
    class SourceMode {
        <<enumeration>>
        AUTO
        CLOUD
        LAN
        MANUAL
        SIMULATION
    }
    class SourceHealth {
        <<enumeration>>
        OK
        DEGRADED
        UNAVAILABLE
    }
    class MetricType {
        <<enumeration>>
        WATER_TEMP
        AIR_TEMP
        HUMIDITY
        PH
        TDS
        POWER_W
        ENERGY_KWH
    }
    class DataQuality {
        <<enumeration>>
        REAL
        SIMULATED
        MANUAL
    }

    class Reading {
        +SourceKind source
        +str source_device_id
        +MetricType metric
        +float value
        +str unit
        +datetime ts
        +DataQuality quality
    }
    class Device {
        +str id
        +str name
        +DeviceType type
        +bool online
        +dict properties
        +SourceKind source
    }
    class CommandResult {
        +bool ok
        +str device_id
        +str command
        +str message
        +datetime executed_at
        +bool simulated
    }
    class EnergyPoint {
        +date date
        +float kwh
    }
    class SourceCapabilities {
        +bool read_metrics
        +bool read_devices
        +bool control_device
        +bool run_scene
        +bool statistics
    }
    class HealthStatus {
        +SourceHealth state
        +str detail
        +datetime checked_at
    }

    class DataSource {
        <<protocol>>
        +str name
        +SourceKind kind
        +capabilities() SourceCapabilities
        +credential_configured() bool
        +health() HealthStatus
        +read_metrics(metric, since, until, device_id) List~Reading~
        +read_devices() List~Device~
        +control_device(device_id, command) CommandResult
        +run_scene(scene_id) CommandResult
        +get_statistics(device_id, days) List~EnergyPoint~
    }
    class MijiaCloudSource {
        -bool _available
        -MiijaClient client
        +capabilities() SourceCapabilities
        +credential_configured() bool
        +health() HealthStatus
        +read_metrics(metric, since, until, device_id) List~Reading~
        +read_devices() List~Device~
        +control_device(device_id, command) CommandResult
        +run_scene(scene_id) CommandResult
        +get_statistics(device_id, days) List~EnergyPoint~
    }
    class MijiaMiIOSource {
        -bool _available
        -dict devices_cfg
        +capabilities() SourceCapabilities
        +credential_configured() bool
        +health() HealthStatus
        +read_devices() List~Device~
        +control_device(device_id, command) CommandResult
    }
    class ManualSource {
        -ReadingRepo repo
        +capabilities() SourceCapabilities
        +credential_configured() bool
        +health() HealthStatus
        +read_metrics(metric, since, until, device_id) List~Reading~
    }
    class SimulationSource {
        -int seed
        +capabilities() SourceCapabilities
        +credential_configured() bool
        +health() HealthStatus
        +read_metrics(metric, since, until, device_id) List~Reading~
        +read_devices() List~Device~
        +control_device(device_id, command) CommandResult
        +get_statistics(device_id, days) List~EnergyPoint~
    }
    class DataSourceManager {
        -Settings settings
        -Dict~SourceKind,DataSource~ sources
        -SourceMode mode
        -DataSource active_source
        -Dict failure_counts
        -asyncio.Task probe_task
        +active() DataSource
        +status() SourceStatusDTO
        +read_metrics(metric, since, until) List~Reading~
        +read_devices() List~Device~
        +control_device(device_id, command) CommandResult
        +run_scene(scene_id) CommandResult
        +test_connection(kind) TestResultDTO
        +set_mode(mode) SourceStatusDTO
        +reload_credentials() SourceStatusDTO
        +probe_once() None
        +start_probe() None
    }

    class Creature {
        +int id
        +int owner_id
        +str name
        +str category
        +int count
        +str added_on
        +str status
        +str note
        +float unit_price
    }
    class MaintenanceTask {
        +int id
        +int owner_id
        +str title
        +str type
        +str last_done_on
        +int interval_days
        +str next_due_on
        +str status
    }
    class MaintenanceLog {
        +int id
        +int task_id
        +str done_on
        +str done_at
        +str next_due_on
    }
    class AppSetting {
        +int id
        +int owner_id
        +str key
        +str value_json
    }

    class BaseRepository {
        <<generic T>>
        +int owner_id
        +get(id) T
        +list(filters) List~T~
        +create(data) T
        +update(id, data) T
        +delete(id) bool
    }
    class CreatureRepo
    class MaintenanceRepo {
        +list_due(today) List~MaintenanceTask~
        +add_log(task, done_on, next_due) MaintenanceLog
    }
    class ReadingRepo {
        +query(metric, since, until, sources) List~Reading~
        +bulk_upsert(items) int
        +latest(metrics) dict
    }
    class SettingRepo {
        +get(key, default) Any
        +set(key, value) AppSetting
    }

    class CreatureService {
        +list(filters) dict
        +create(data) Creature
        +update(id, data) Creature
        +delete(id) bool
    }
    class MaintenanceService {
        +list(view) dict
        +check_in(id, done_on, note) dict
        +today_tasks() List~dict~
        +refresh_overdue() None
    }
    class ReadingService {
        +trend(metric, days, sources) dict
        +latest() dict
        +create_manual(data) Reading
    }
    class DashboardService {
        +summary() dict
    }
    class DeviceService {
        +list_devices() List~Device~
        +control(device_id, command) CommandResult
        +run_scene(scene_id) CommandResult
        +energy(device_id, days) List~EnergyPoint~
    }
    class AlertService {
        +evaluate(metrics, devices, settings) List~dict~
    }

    DataSource <|.. MijiaCloudSource
    DataSource <|.. MijiaMiIOSource
    DataSource <|.. ManualSource
    DataSource <|.. SimulationSource
    DataSourceManager o-- DataSource : 注册与降级
    DataSourceManager --> SourceMode
    DataSourceManager --> HealthStatus
    DataSource --> Reading
    DataSource --> Device
    DataSource --> SourceCapabilities
    DataSource --> CommandResult

    BaseRepository <|-- CreatureRepo
    BaseRepository <|-- MaintenanceRepo
    BaseRepository <|-- ReadingRepo
    BaseRepository <|-- SettingRepo
    CreatureService --> CreatureRepo
    CreatureService --> Creature
    MaintenanceService --> MaintenanceRepo
    MaintenanceRepo --> MaintenanceTask
    MaintenanceRepo --> MaintenanceLog
    MaintenanceTask "1" -- "*" MaintenanceLog : 打卡记录
    ReadingService --> ReadingRepo
    ReadingRepo --> Reading
    DeviceService --> DataSourceManager
    DashboardService --> ReadingService
    DashboardService --> MaintenanceService
    DashboardService --> CreatureService
    DashboardService --> DeviceService
    DashboardService --> AlertService
    AlertService --> SettingRepo
    SettingRepo --> AppSetting
    Reading --> MetricType
    Reading --> DataQuality
    Reading --> SourceKind
```

#### 3.4 REST API 完整清单

**通用规则**：除 `/api/health` 外，所有响应体为 `{ "code": 0, "data": ..., "message": "ok" }`；错误为 `{ "code": 4001, "data": null, "message": "..." }`；JSON 字段统一 **camelCase**；时间 `ISO8601 UTC`，日期 `YYYY-MM-DD`。

| # | 方法 | 路径 | 请求体 / 查询参数 | 成功响应 `data` | 状态码 |
|---|---|---|---|---|---|
| 1 | GET | `/api/health` | — | `{"ok": true}`（**裸响应，不包信封**） | 200 |
| 2 | GET | `/api/status` | — | `SourceStatusDTO` | 200 |
| 3 | GET | `/api/dashboard/summary` | — | `DashboardSummaryDTO` | 200 |
| 4 | GET | `/api/creatures` | `category?`, `status?` | `{items: CreatureDTO[], stats: {speciesCount, totalCount, activeCount}}` | 200 |
| 5 | GET | `/api/creatures/{id}` | — | `CreatureDTO` | 200 / 404 |
| 6 | POST | `/api/creatures` | `{name, category, count, addedOn, status?, note?, unitPrice?}` | `CreatureDTO` | 201 / 400 |
| 7 | PUT | `/api/creatures/{id}` | 同创建（部分字段可省） | `CreatureDTO` | 200 / 404 |
| 8 | DELETE | `/api/creatures/{id}` | — | `{deleted: true}` | 200 / 404 |
| 9 | GET | `/api/maintenance` | `view=pending\|all` | `{items: MaintenanceDTO[], stats: {pending, overdue, doneThisWeek}}` | 200 |
| 10 | GET | `/api/maintenance/{id}` | — | `MaintenanceDTO` | 200 / 404 |
| 11 | POST | `/api/maintenance` | `{title, type, intervalDays, lastDoneOn?, nextDueOn, note?}` | `MaintenanceDTO` | 201 / 400 |
| 12 | PUT | `/api/maintenance/{id}` | 同创建（部分） | `MaintenanceDTO` | 200 / 404 |
| 13 | DELETE | `/api/maintenance/{id}` | — | `{deleted: true}` | 200 / 404 |
| 14 | POST | `/api/maintenance/{id}/check-in` | `{doneOn?: YYYY-MM-DD, note?}` | `{task: MaintenanceDTO, log: MaintenanceLogDTO}` | 200 / 404 / 409 |
| 15 | GET | `/api/readings` | `metric?`, `days=7\|30\|90`, `from?`, `to?`, `source?` | `{items: ReadingDTO[], targetBand: {min:23,max:24,unit:"°C"}, range:{from,to}}` | 200 |
| 16 | GET | `/api/readings/latest` | `metrics=WATER_TEMP,PH,TDS` | `{metrics: {waterTemp: ReadingDTO\|null, ph: ..., tds: ...}}` | 200 |
| 17 | POST | `/api/readings` | `{metric, value, unit?, ts?, note?}`（来源强制 MANUAL） | `ReadingDTO` | 201 / 400 |
| 18 | DELETE | `/api/readings/{id}` | — | `{deleted: true}`；非 MANUAL 记录返回 409 | 200 / 404 / 409 |
| 19 | GET | `/api/devices` | — | `{items: DeviceDTO[], source: SourceKind}` | 200 |
| 20 | GET | `/api/devices/{id}/energy` | `days=7` | `{points: EnergyPointDTO[]}`（P1） | 200 / 404 |
| 21 | POST | `/api/devices/{id}/command` | `{command: "ON"\|"OFF"}` | `CommandResultDTO`（仿真 `simulated=true`） | 200 / 400 / 404 / 503 |
| 22 | POST | `/api/scenes/{sceneId}/run` | — | `CommandResultDTO` | 200 / 404 / 503 |
| 23 | GET | `/api/datasource/sources` | — | `{sources: SourceDescriptorDTO[]}`（含 configured/health/capabilities，**无凭证值**） | 200 |
| 24 | POST | `/api/datasource/test` | `{kind: SourceKind}` | `{ok: bool, detail: str(脱敏), latencyMs: int, checkedAt}` | 200 / 400 |
| 25 | PUT | `/api/datasource/mode` | `{mode: SourceMode}` | `SourceStatusDTO`（热切换，无需重启） | 200 / 400 |
| 26 | PUT | `/api/datasource/credentials` | `{kind: "CLOUD"\|"LAN", fields: {userId?, ssecurity?, deviceId?, serviceToken?, lanDevicesJson?}}` | `{savedKeys: string[], message}`（**绝不回显明文**） | 200 / 400 |
| 27 | POST | `/api/datasource/refresh` | — | `SourceStatusDTO`（强制重探 + 重载 .env） | 200 |
| 28 | GET | `/api/settings` | — | `{alertRules: {...}, sceneIds: string[], targetBand: {...}}` | 200 |
| 29 | PUT | `/api/settings` | `{alertRules?, sceneIds?, targetBand?}` | 同上 | 200 / 400 |
| 30 | GET | `/api/export?format=json\|csv` | — | 文件流（`application/json` / `text/csv`），含 `version`、`exportedAt`（P1） | 200 |

**核心 DTO 字段说明**

- `SourceStatusDTO`：`{mode, activeSource, sourceHealth, isSimulation, degradedReason, sources: SourceDescriptorDTO[], updatedAt}`
- `SourceDescriptorDTO`：`{kind, name, configured, health, detail, capabilities}` —— `configured` 仅布尔，`detail` 已脱敏。
- `DashboardSummaryDTO`：`{metrics: {waterTemp, ph, tds, fishCount, deviceOnlineCount}, trend: ReadingDTO[], todayTasks: MaintenanceDTO[], devices: DeviceDTO[], alerts: AlertDTO[], source: SourceStatusDTO, generatedAt}`
- `AlertDTO`：`{level: "WARN"|"DANGER", code, message, metric, value}`
- `ReadingDTO`：`{id?, metric, value, unit, source, quality, ts, sourceDeviceId?, note?}`
- `CommandResultDTO`：`{ok, deviceId, command, message, executedAt, simulated}`

**错误码约定**：`0` 成功；`1001` 参数校验失败；`2001` 资源不存在；`3001` 状态冲突（如删除非手动记录）；`4001` 数据源不可用/凭证失效（HTTP 503，detail 脱敏）；`5001` 内部错误。

---

### 4. 程序调用流程（Mermaid sequenceDiagram）

#### 4.1 仪表盘加载与数据源自动降级（含凭证热生效）

```mermaid
sequenceDiagram
    autonumber
    actor U as 用户
    participant P as DashboardPage
    participant C as api/client
    participant R as dashboard API
    participant S as DashboardService
    participant M as DataSourceManager
    participant CL as MijiaCloudSource
    participant LA as MijiaMiIOSource
    participant SI as SimulationSource
    participant RP as ReadingRepo

    U->>P: 打开首页 /
    P->>C: GET /api/dashboard/summary
    C->>R: HTTP 请求
    R->>S: summary()
    S->>M: active()
    M->>CL: credential_configured()
    CL-->>M: false (.env 无凭证)
    M->>LA: credential_configured()
    LA-->>M: false (无 MIIO_DEVICES_JSON)
    M->>SI: health()
    SI-->>M: OK
    M-->>S: active = SimulationSource
    S->>M: read_metrics(WATER_TEMP, now-30d, now)
    M->>SI: read_metrics(...)
    SI-->>M: 30 天确定性序列 (quality=SIMULATED)
    S->>RP: query(metric, since, until, sources=[MANUAL])
    RP-->>S: 手动录入记录 (quality=MANUAL)
    S->>S: 合并按 ts 排序 + AlertService.evaluate()
    S-->>R: DashboardSummaryDTO(isSimulation=true)
    R-->>C: {code:0, data:{...}}
    C-->>P: 渲染指标/趋势/待办/设备
    P->>P: SourceBadge 显示「演示模式 · 仿真数据」

    Note over U,M: 用户在数据源设置页保存凭证（写 .env，不重启）
    U->>P: 填写凭证并保存
    P->>C: PUT /api/datasource/credentials
    C->>M: reload_credentials()
    M->>CL: 重建客户端 + health()
    CL-->>M: OK (真实设备可读)
    M-->>C: SourceStatusDTO(activeSource=CLOUD, isSimulation=false)
    C-->>P: 徽标切为「米家云端 · 实时」
    P->>C: 重新 GET /api/dashboard/summary
    C-->>P: 真实数据 + quality=REAL

    Note over M,SI: 真实源失效（后台 10s 探活，连续 2 次失败 ≤30s）
    M->>CL: probe_once() 超时/异常
    CL-->>M: UNAVAILABLE(脱敏原因)
    M->>M: failureCounts[CLOUD] += 1
    M->>CL: probe_once() 第 2 次失败
    M->>SI: 切换 active = SimulationSource
    M->>M: 发布状态事件 degradedReason
    P->>C: 15s 轮询 GET /api/status
    C-->>P: isSimulation=true + 降级原因
    P->>P: 徽标恢复「演示模式 · 仿真数据」并提示原因
```

#### 4.2 设备控制下发（含仿真拦截与失败反馈）

```mermaid
sequenceDiagram
    autonumber
    actor U as 用户
    participant DC as DeviceCard
    participant CD as ConfirmDialog
    participant C as api/client
    participant A as devices API
    participant DS as DeviceService
    participant M as DataSourceManager
    participant MI as MijiaMiIOSource
    participant CL as MijiaCloudSource
    participant SI as SimulationSource
    participant T as Toast

    U->>DC: 点击「打开过滤泵」
    DC->>CD: 打开二次确认（演示模式文案）
    CD-->>U: 用户确认
    CD->>C: POST /api/devices/{id}/command {command:"ON"}
    C->>A: HTTP 请求
    A->>DS: control(deviceId, ON)
    DS->>M: control_device(deviceId, ON)
    M->>M: active() 判定当前来源
    alt 仿真 / manual 模式
        M->>SI: control_device(...)
        SI-->>M: CommandResult(ok=true, simulated=true)
        Note over SI,M: 不向任何真实设备发指令
    else 局域网 miIO
        M->>MI: control_device(...)
        MI->>MI: 从 .env 读取 IP/token（不入日志）
        MI->>MI: Plug(ip, token).on() (timeout=5s)
        alt 成功
            MI-->>M: CommandResult(ok=true, simulated=false)
        else 超时 / DeviceException
            MI-->>M: CommandResult(ok=false, message 脱敏)
            M->>M: failureCounts[LAN] += 1（达阈值切仿真）
        end
    else 米家云端
        M->>CL: control_device(...)
        CL->>CL: set_devices_prop(did, prop, value)
        CL-->>M: CommandResult(ok/simulated=false)
    end
    M-->>DS: CommandResult
    DS-->>A: CommandResultDTO
    A-->>C: {code:0 or 4001, data:{...}}
    C-->>DC: 更新卡片状态
    C-->>T: 成功/失败结果反馈（失败显示脱敏原因）
    T-->>U: 可见反馈
    DC->>C: GET /api/devices 刷新在线状态
```

#### 4.3 维护一键打卡（补充流程）

```mermaid
sequenceDiagram
    autonumber
    actor U as 用户
    participant ML as MaintenanceList
    participant C as api/client
    participant A as maintenance API
    participant S as MaintenanceService
    participant RP as MaintenanceRepo

    U->>ML: 点击逾期任务「一键打卡」
    ML->>C: POST /api/maintenance/{id}/check-in {doneOn: 今日}
    C->>A: HTTP 请求
    A->>S: check_in(id, doneOn, note)
    S->>RP: get(id)
    RP-->>S: MaintenanceTask
    S->>S: nextDueOn = doneOn + intervalDays（自然日, Asia/Shanghai）
    S->>RP: add_log(task, doneOn, nextDueOn)
    S->>RP: update(task.id, {lastDoneOn, nextDueOn, status:PENDING})
    RP-->>S: 更新后的任务
    S-->>A: {task, log}
    A-->>C: {code:0, data:{...}}
    C-->>ML: 刷新列表 + 今日待办徽标数量减少
```

---

### 5. Anything UNCLEAR（架构层待明确事项与已作假设）

| # | 事项 | 当前假设/处理 | 需谁确认 |
|---|---|---|---|
| U1 | `mijiaAPI` 包的真实 API 签名与版本（类名/登录方式/属性名） | 全部封装在 `cloud.py` 的 `MijiaCloudClient` 内，采用可选导入 + 显式方法映射；工程师安装后可据实际 `dir()` 微调，**不影响其他模块** | 用户提供凭证后联调 |
| U2 | 水温数据来源（室温还是缸内探头） | 假设水温/TDS/pH 以手动录入 + 仿真为主；米家主要提供环境温度与插座功率；`get_statistics` 仅用于耗电 | 用户 |
| U3 | 具体设备清单、型号、did、场景 ID | 通过 `.env` 的 `MIIO_DEVICES_JSON` / `app_settings.sceneIds` 配置，代码不写死 | 用户 |
| U4 | 「保存凭证无需重启」与「凭证只在 .env」的张力 | 采用服务端写项目根 `.env`（权限 0600、只追加/更新指定键、不回显），`DataSourceManager.reload_credentials()` 热重载；这是本设计的安全权衡 | 用户/交付总监确认可接受 |
| U5 | 旧 fish-tank-saas 数据是否迁移 | 假设不迁移；两份 HTML 仅作只读风格参考 | 用户 |
| U6 | 部署形态（仅本机 or 局域网可访问） | 默认 `127.0.0.1:8000`；需要局域网访问时改 `API_HOST=0.0.0.0` 并配合 IoT VLAN | 用户 |
| U7 | 告警阈值默认值 | 水温 <20°C 或 >30°C；功率 <5W 持续 3 分钟；可在设置页改；仿真永不触发伪告警 | 用户可后续调整 |
| U8 | 图表库 | 选 Recharts（见 1.2）；若后续记录量 >1 万点再评估 ECharts | 团队内部 |

---

## Part B · 任务分解

### 6. 依赖包列表

#### 6.1 前端 `frontend/package.json`

**dependencies**
```
react@^18.3.1                 UI 框架
react-dom@^18.3.1             DOM 渲染
react-router-dom@^6.26.0      页面路由
@mui/material@^5.16.7         组件底座
@mui/icons-material@^5.16.7   图标
@emotion/react@^11.13.0       MUI 样式引擎
@emotion/styled@^11.13.0      MUI 样式引擎
recharts@^2.12.7              趋势图/耗电图
zustand@^4.5.5                全局状态
axios@^1.7.5                  HTTP 客户端
dayjs@^1.11.13                日期处理
```

**devDependencies**
```
vite@^5.4.8                   构建工具
@vitejs/plugin-react@^4.3.1   React 插件
typescript@^5.6.2             TS 编译器
tailwindcss@^3.4.13           原子化 CSS
postcss@^8.4.47               CSS 处理
autoprefixer@^10.4.20         浏览器兼容
@types/react@^18.3.11         React 类型
@types/react-dom@^18.3.0      ReactDOM 类型
```

#### 6.2 后端 `backend/requirements.txt`（必装）

```
fastapi>=0.110,<1.0           Web 框架
uvicorn[standard]>=0.27,<1.0  ASGI 服务器
sqlalchemy>=2.0,<3.0          ORM
pydantic>=2.6,<3.0            数据校验
pydantic-settings>=2.2,<3.0   配置/env 读取
python-dotenv>=1.0            .env 读写
httpx>=0.27,<1.0              米家 HTTP 调用（云端源可选依赖的传输层）
```

#### 6.3 后端 `backend/requirements-optional.txt`（**可选，真实接入才装**）

```
mijiaAPI>=1.0                 米家云端适配器依赖（缺失时 CLOUD=UNAVAILABLE，自动降级）
python-miio>=0.5.12           米家局域网 miIO 适配器依赖（缺失时 LAN=UNAVAILABLE，自动降级）
```

#### 6.4 后端 `backend/requirements-dev.txt`

```
pytest>=8.2                   单元测试
httpx>=0.27                   TestClient 依赖
```

> 关键约束：`pip install -r requirements.txt` 后即使**不装 optional**，系统也必须能启动并完整演示（P0/R-P0-07）。

---

### 7. 任务列表（有序，依赖明确，≤5 个任务）

#### T01 · 项目基础设施与全局契约

- **优先级**：P0
- **依赖**：无
- **源文件**：
  `README.md`、`.gitignore`、`.env.example`、`start.bat`、`start.sh`、`data/.gitkeep`、
  `backend/requirements.txt`、`backend/requirements-optional.txt`、`backend/requirements-dev.txt`、
  `backend/app/__init__.py`、`backend/app/main.py`（骨架）、`backend/app/config.py`、`backend/app/db/base.py`、`backend/app/db/init_db.py`（骨架）、`backend/app/middleware/errors.py`、`backend/app/api/router.py`（骨架）、`backend/app/api/health.py`、
  `frontend/package.json`、`frontend/index.html`、`frontend/vite.config.ts`、`frontend/tsconfig.json`、`frontend/tsconfig.node.json`、`frontend/tailwind.config.ts`、`frontend/postcss.config.js`、`frontend/.env.example`、`frontend/public/favicon.svg`、`frontend/src/main.tsx`、`frontend/src/App.tsx`（骨架）、`frontend/src/index.css`、`frontend/src/theme/tokens.ts`、`frontend/src/theme/muiTheme.ts`、`frontend/src/types/*.ts`、`frontend/src/api/client.ts`、`frontend/src/utils/format.ts`、`frontend/src/utils/date.ts`
- **验收点**：
  1. 空 `.env` 下 `start.bat` 一键启动成功，`GET /api/health` 返回裸 `{"ok": true}`；
  2. 前端能访问，`/api` proxy 生效，design token CSS 变量与 MUI 主题同源生效；
  3. 未安装 optional 依赖不导致任何导入错误；`.env` 与 `*.db` 已被 gitignore。

#### T02 · 数据层与数据源适配层

- **优先级**：P0
- **依赖**：T01
- **源文件**：
  `backend/app/models/enums.py`、`backend/app/models/creature.py`、`backend/app/models/maintenance.py`、`backend/app/models/reading.py`、`backend/app/models/device.py`、`backend/app/models/setting.py`、`backend/app/models/__init__.py`、
  `backend/app/repositories/base.py`、`creature_repo.py`、`maintenance_repo.py`、`reading_repo.py`、`device_repo.py`、`setting_repo.py`、`__init__.py`、
  `backend/app/datasources/base.py`、`manager.py`、`cloud.py`、`lan.py`、`manual.py`、`simulation.py`、`__init__.py`、
  `backend/app/utils/timeutil.py`、`backend/app/utils/redact.py`、`backend/app/services/seed_service.py`
- **验收点**：
  1. 6 张表建表成功，重启后数据保留；`owner_id` 默认 1 且仓储统一过滤；
  2. 空凭证时 `manager.active()` 返回 `SimulationSource`，30 天连续数据可查，温度在 23–24°C 基线附近；
  3. `cloud.py` / `lan.py` 在依赖库缺失或被删除时仍可 import，源状态为 UNAVAILABLE 且原因脱敏；
  4. seed 幂等：重复启动不产生重复预置数据（10 条鱼 + 莫斯等水草、维护任务）。

#### T03 · 后端业务服务与 REST API

- **优先级**：P0
- **依赖**：T01、T02
- **源文件**：
  `backend/app/schemas/*.py`（common/creature/maintenance/reading/device/datasource/dashboard/setting）、
  `backend/app/services/creature_service.py`、`maintenance_service.py`、`reading_service.py`、`dashboard_service.py`、`device_service.py`、`alert_service.py`、`export_service.py`、`__init__.py`、
  `backend/app/api/deps.py`、`dashboard.py`、`creatures.py`、`maintenance.py`、`readings.py`、`devices.py`、`datasource.py`、`settings.py`、`export.py`、`__init__.py`、
  `backend/app/middleware/errors.py`（补全异常处理）
- **验收点**：
  1. 第 3.4 节 30 个接口全部可用，除 health 外统一 `{code,data,message}` 信封，camelCase；
  2. 打卡后 `nextDueOn = doneOn + intervalDays`，生成日志，逾期项高亮数据可查；
  3. 手动录入与仿真/真实记录出现在同一趋势接口；非 MANUAL 记录删除返回 409；
  4. 凭证写入只更新 `.env`、不入库不回显；`PUT /api/datasource/mode` 与 `/credentials` 无需重启即生效；
  5. 控制接口在仿真模式返回 `simulated=true` 且不触发真实指令；真实源异常返回 503 + 脱敏原因。

#### T04 · 前端页面与组件实现

- **优先级**：P0
- **依赖**：T01（接口类型契约在 T01 已定义，可与 T03 并行开发；联调在 T05）
- **源文件**：
  `frontend/src/router/index.tsx`、`frontend/src/store/useAppStore.ts`、`frontend/src/hooks/useApi.ts`、`usePolling.ts`、`useMediaQuery.ts`、
  `frontend/src/components/layout/*.tsx`（AppShell/TopBar/SideNav/BottomTabBar/SectionHeading/SourceBadge）、
  `frontend/src/components/common/*.tsx`（Panel/StatCard/StatusDot/EmptyState/Loading/ConfirmDialog/Toast）、
  `frontend/src/components/charts/TrendChart.tsx`、`EnergyChart.tsx`、
  `frontend/src/components/creature/*.tsx`、`frontend/src/components/maintenance/*.tsx`、`frontend/src/components/device/*.tsx`、`frontend/src/components/datasource/*.tsx`、
  `frontend/src/pages/DashboardPage.tsx`、`AquariumPage.tsx`、`CreaturesPage.tsx`、`MaintenancePage.tsx`、`DevicesPage.tsx`、`DataSourcePage.tsx`
- **验收点**：
  1. 6 个页面全部可导航，中文文案完整；仪表盘含水温主卡、pH/TDS/鱼只次卡、趋势图、今日待办、设备状态；
  2. 趋势图 7/30/90 切换正常，≥2 点出图，23–24°C 目标带浅色区间，hover 显示日期数值；
  3. 视觉符合编辑风：衬线大标题、编号区块、1px 细线、暖金强调 ≤5%、无渐变发光；
  4. 1280px 三栏 / 768–1279px 图标导航+右栏下折 / <768px 单栏底部标签，均无横向溢出与重叠；
  5. 顶栏徽标随 `/api/status` 的 `isSimulation` 切换，15s 轮询生效。

#### T05 · 集成联调、测试与交付文档

- **优先级**：P0（测试/文档为 P1 交付质量项）
- **依赖**：T03、T04
- **源文件**：
  `backend/tests/conftest.py`、`test_health.py`、`test_crud_api.py`、`test_datasource_manager.py`、
  `docs/API.md`、`docs/DEPLOYMENT.md`、`docs/class-diagram.mermaid`、`docs/sequence-diagram.mermaid`、`docs/system_design.md`、
  `README.md`（补全）、`start.bat` / `start.sh`（联调后修正）
- **验收点**：
  1. 空 `.env` 全新启动：全页面可用、趋势图连续 30 天、显著「演示模式 · 仿真数据」徽标（R-P0-07 核心验收）；
  2. 后端 pytest 全通过；前端 `npm run build` 零错误；
  3. 端到端走通：档案 CRUD → 维护打卡 → 手动补录 → 趋势同图 → 设备开关（演示）→ 数据源切换；
  4. 真实凭证配置路径可验证（用户未提供凭证时用 mock 单测覆盖 `health()==OK` 分支）；
  5. 安全检查：`grep` 确认无硬编码 token、`.env` 未被提交、前端包内无凭证字段。

---

### 8. 共享知识 / 跨文件约定（工程师必读）

1. **API 响应格式**：除 `GET /api/health` 返回裸 `{"ok": true}` 外，一律 `{code, data, message}`；`code=0` 成功。错误码段：1xxx 参数、2xxx 未找到、3xxx 冲突、4xxx 数据源（HTTP 503）、5xxx 内部。
2. **命名规范**：后端 Python 用 `snake_case`（文件、函数、ORM 字段）；前端 TS 用 `camelCase`；API JSON 用 `camelCase`（Pydantic 用 `alias_generator=to_camel` + `populate_by_name=True`）；枚举值全大写。
3. **时间约定**：存储统一 `ISO8601 UTC`（`2025-06-01T02:30:00Z`，TEXT）；业务日期 `YYYY-MM-DD`，按 `Asia/Shanghai` 自然日聚合；前端展示转本地时区；`dayjs` 负责格式化。
4. **单用户边界**：所有 ORM 查询必须带 `owner_id=1`（由 `BaseRepository` 统一注入）；API 不接收、不返回 `owner_id`。
5. **凭证安全**：
   - 唯一存放位置：项目根 `.env`（`PUT /api/datasource/credentials` 由服务端写入，权限 0600）；
   - 禁止写入数据库、日志、异常 message、前端响应；`redact.py` 统一把密钥显示为 `****尾4位`；
   - 设备表只存 `config_ref`（环境变量引用名），绝不存 IP/token。
6. **环境变量键名**（`.env.example` 必须包含）：
   ```
   DATA_SOURCE_MODE=auto          # auto|cloud|lan|manual|simulation
   DB_PATH=./data/smart_aquarium.db
   TARGET_TEMP_MIN=23
   TARGET_TEMP_MAX=24
   SIM_SEED=42
   PROBE_INTERVAL_SEC=10
   DEGRADE_AFTER_FAILURES=2
   API_HOST=127.0.0.1
   API_PORT=8000
   LOG_LEVEL=INFO
   # 米家云端（可选，真实接入时填写）
   MIJIA_USER_ID=
   MIJIA_SSECURITY=
   MIJIA_DEVICE_ID=
   MIJIA_SERVICE_TOKEN=
   # 米家局域网（可选）
   MIIO_DEVICES_JSON=             # [{"name":"过滤泵插座","ip":"192.168.1.23","token":"...","type":"SMART_PLUG"}]
   ```
7. **Design Token 变量名**（`index.css :root` 定义，Tailwind/MUI 引用同一组）：
   ```
   --bg:#0E1116; --surface:#151A21; --surface-2:#1C222B;
   --text:#E8E6DF; --text-2:#A8A79F; --text-3:#6E727B;
   --accent:#C8A45C; --line:rgba(255,255,255,.08);
   --temp:#D98E5B; --ph:#7FA8C9; --tds:#8FBF9F;
   --ok:#7FA88F; --warn:#D9A441; --danger:#C4604E;
   --radius:5px; --gap-card:18px; --gap-section:40px;
   --serif:'Noto Serif SC','Songti SC',Georgia,serif;
   --sans:'Inter','PingFang SC',system-ui,sans-serif;
   ```
   禁止：高饱和蓝紫渐变、拟物水波纹、大图标堆叠、动画闪烁、纯黑背景。
8. **数据源接口签名（唯一契约，不得随意更改）**：
   ```python
   class DataSource(Protocol):
       name: str
       kind: SourceKind
       def capabilities(self) -> SourceCapabilities: ...
       def credential_configured(self) -> bool: ...
       def health(self) -> HealthStatus: ...
       def read_metrics(self, metric: MetricType, since: datetime,
                        until: datetime, device_id: str | None = None) -> list[Reading]: ...
       def read_devices(self) -> list[Device]: ...
       def control_device(self, device_id: str, command: DeviceCommand) -> CommandResult: ...
       def run_scene(self, scene_id: str) -> CommandResult: ...
       def get_statistics(self, device_id: str, days: int = 7) -> list[EnergyPoint]: ...
   ```
9. **可选导入模式（所有真实适配器必须遵循）**：
   ```python
   try:
       from mijiaAPI import mijiaAPI  # 或 from miio import Plug, DeviceException
       _AVAILABLE = True
   except ImportError:
       _AVAILABLE = False
   # health() 在 _AVAILABLE=False 时返回 UNAVAILABLE + "依赖未安装（可选）"，不抛异常到路由层
   ```
10. **降级规则**：`auto` 按 `[Cloud, LAN, Manual, Simulation]` 顺序探测；只有 `credential_configured() and health()==OK` 才可选；连续失败达 `DEGRADE_AFTER_FAILURES` 切 `SimulationSource`；仿真数据 `quality=SIMULATED` 且 `is_simulation=true`，绝不伪装真实数据或触发告警。
11. **单位规范**：温度 `°C`、功率 `W`、耗电 `kWh`、TDS `ppm`、湿度 `%`、pH 无单位（存空串）；厂商字段在适配器内部映射为规范模型。
12. **提交规范**：每完成一个任务用 `git status` 自查；`.env`、`.db`、`dist`、`node_modules` 不得进入版本库；中文注释与中文 UI 文案。

---

### 9. 任务依赖图（Mermaid）

```mermaid
graph LR
    T01["T01 项目基础设施与全局契约<br/>配置/入口/依赖/Design Token/类型"] --> T02["T02 数据层与数据源适配层<br/>ORM/仓储/四适配器/Manager/Seed"]
    T01 --> T04["T04 前端页面与组件<br/>布局/图表/6 页面/交互"]
    T02 --> T03["T03 后端服务与 REST API<br/>DTO/Service/Router/异常处理"]
    T03 --> T05["T05 集成联调测试与文档<br/>pytest/build/e2e/交付文档"]
    T04 --> T05
```

> 并行提示：T02 与 T04 可在 T01 完成后并行推进；T03 依赖 T02 的数据契约；T05 汇合两者做端到端验收。

---

> **增量设计（2025 追加）**：语义指标绑定与设备属性映射见 `docs/METRIC_BINDING_DESIGN.md`；该增量为本文档的最小补丁，冲突处以增量文档为准。新增交付物还包括 `Dockerfile`、`.dockerignore`、`docker-compose.yml`、`.github/workflows/ci.yml`、`.github/workflows/release.yml`。

**文档结束** · 架构师：高见远（Gao）· 所有实现以本文档与 PRD v1.0 为准，冲突时以 PRD 的业务验收标准优先。
