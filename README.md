# 智慧鱼缸系统 · Smart Aquarium

[![CI · 测试与构建](https://github.com/OWNER/smart-aquarium/actions/workflows/ci.yml/badge.svg)](https://github.com/OWNER/smart-aquarium/actions/workflows/ci.yml)
[![Docker Hub](https://img.shields.io/docker/v/OWNER/smart-aquarium?label=docker%20hub&sort=semver)](https://hub.docker.com/r/OWNER/smart-aquarium)
[![GHCR](https://img.shields.io/badge/ghcr.io-smart--aquarium-blue)](https://github.com/OWNER/smart-aquarium/pkgs/container/smart-aquarium)

> 多账户隔离 · 米家数据源接入与仿真降级 · 自定义智能开关 · 深色编辑风工作台
> 发布仓库后请将上方 `OWNER` 替换为实际的 GitHub / Docker Hub 用户名。
> 前端 Vite + React + TS + Tailwind + MUI + Recharts｜后端 FastAPI + SQLAlchemy + SQLite
> 认证：bcrypt + JWT 双令牌｜凭证：Fernet 加密按账户存储｜租户：owner_id 全链路隔离

## 一句话价值

把分散的米家智能设备、水质记录与养鱼日常，收拢成一块克制而专业的工作台，让每一次换水、每一次调温都有据可依、有迹可循。

## 快速开始（空 .env 一键演示）

**前提**：已安装 Python 3.11+、Node.js 18+、npm。

### Windows

```bat
双击 start.bat
```

### macOS / Linux

```bash
chmod +x start.sh
./start.sh
```

脚本会自动：创建 Python 虚拟环境 → 安装必装依赖 → 若 `frontend/dist` 不存在则安装前端依赖并构建 → 启动后端 `127.0.0.1:8000` → 打开浏览器。

启动后访问：

- 应用首页：<http://127.0.0.1:8000/> → 未登录自动跳转登录页
- 健康检查：<http://127.0.0.1:8000/api/health> → `{"ok": true}`（唯一免认证接口）
- API 文档：<http://127.0.0.1:8000/docs>

**首次登录**：若在 `.env` 中设置 `BOOTSTRAP_ADMIN_EMAIL` 与 `BOOTSTRAP_ADMIN_PASSWORD`，启动时自动创建管理员；否则首次访问会进入注册页，**第一个注册者自动成为 bootstrap 账户**。安全密钥 `JWT_SECRET` / `CREDENTIAL_MASTER_KEY` 留空时首次启动自动生成并写入 `.env`（权限 0600）。

**无需任何米家凭证即可演示**：空凭证时数据源落到仿真源，顶栏常驻「演示模式 · 仿真数据」徽标；预置 10 尾鱼、水草档案、维护任务、30 天连续水质曲线。按 v1.2 契约，**无凭证时设备页不展示任何仿真占位开关**，而是显示「未配置数据源 / 前往设置」引导；趋势图仿真历史数据保留作为数据演示。每个新账户的数据（生物、维护、指标定义、开关）均按 owner_id 隔离。

## 手动启动（开发模式）

```bash
# 终端 1：后端
cd backend
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload

# 终端 2：前端
cd frontend
npm install
npm run dev                      # http://127.0.0.1:5173，/api 自动代理到 8000
```

## Docker 一键部署

```bash
# 方式一：本地构建并启动（自动映射 API_PORT，默认 8000）
cp .env.example .env
docker compose up -d --build

# 方式二：直接运行镜像
docker run -d --name smart-aquarium -p 8000:8000 \
  -v "$(pwd)/data:/app/data" --env-file .env smart-aquarium:local
```

容器内 `API_HOST=0.0.0.0`、数据库落在 `/app/data`，`.env` 通过 `env_file` 注入而**不会打进镜像**。详细 Nginx/Caddy 反代、备份与安全组说明见 `docs/DEPLOYMENT.md`。

## 发布流程（GitHub Actions）

1. 将代码推送到 `main` 或 `develop`，或针对这两个分支提交 PR → 触发 `.github/workflows/ci.yml`：后端 pytest、前端构建、Docker 镜像自洽检查（含容器内健康检查）。
2. 打版本标签触发自动发布：

   ```bash
   git tag v1.0.0
   git push origin v1.0.0
   ```

   `.github/workflows/release.yml` 会构建 amd64/arm64 多平台镜像并同时推送到 Docker Hub 与 GHCR，并创建带 Release Notes 的 GitHub Release。

3. 需在仓库 Settings → Secrets and variables → Actions 配置：

   | Secret | 说明 |
   |---|---|
   | `DOCKERHUB_USERNAME` | Docker Hub 用户名 |
   | `DOCKERHUB_TOKEN` | Docker Hub Access Token（非登录密码） |

   `GITHUB_TOKEN` 由 GitHub 自动提供，无需手动配置；`packages: write` 权限已在 workflow 中声明。

## 真实米家接入

在「06 数据源设置」页按账户填写凭证并保存：

1. 云端凭证：`userId` / `ssecurity` / `deviceId` / `serviceToken`。
2. 局域网凭证：`lanDevicesJson`，格式为 JSON 数组：

   ```json
   [{"name":"过滤泵插座","ip":"192.168.1.23","token":"32位token","type":"SMART_PLUG"}]
   ```

3. 可选依赖（仅在需要真实接入时安装）：

   ```bash
   pip install -r backend/requirements-optional.txt
   ```

4. 服务端用 `CREDENTIAL_MASTER_KEY`（Fernet）加密后写入 `user_credentials` 表，密文入库；API 只回显 `savedKeys` 键名，**绝不回显明文**；保存后立即热重载，无需重启。
5. 点击「测试连接」查看脱敏后的连接结果；保存后顶栏徽标会切换为「米家云端 · 实时」或「局域网 miIO · 实时」。

> **安全说明**：米家凭证按账户加密入库（非 `.env`），不写日志、不返回前端；主密钥 `CREDENTIAL_MASTER_KEY` 只在项目根 `.env`（已 gitignore，权限 0600）。旧版 `.env` 中的米家凭证会在首次启动时一次性导入 bootstrap 账户，导入后请手工清理明文。设备表 `config_ref` 只存环境变量引用名，绝不存 IP/token。建议使用 IoT 独立 VLAN。

## 数据源策略

| 模式 | 行为 |
|---|---|
| `auto`（默认） | 优先米家云端 → 局域网；均不可用则仿真。手动录入始终作为补充源并入趋势图 |
| `cloud` / `lan` | 锁定单一真实源；不可用时自动降级为仿真并标注原因 |
| `manual` | 仅使用手动录入数据，控制指令回退仿真并标记 `simulated=true` |
| `simulation` | 强制仿真 |

后台每 10 秒轻量探活，连续 2 次失败即切换仿真（最坏 30 秒内）；前端每 15 秒轮询 `/api/status` 同步徽标。仿真数据质量标记为 `SIMULATED`，**永不触发伪告警**。

## 目录结构

```text
smart-aquarium/
├── .env.example              # 全部环境变量样例
├── start.bat / start.sh      # 一键启动脚本
├── data/                     # SQLite 数据库（运行时生成，已 gitignore）
├── docs/                     # PRD / 架构设计 / API / 部署说明
├── backend/
│   ├── requirements*.txt     # 必装 / 可选 / 开发依赖
│   └── app/
│       ├── api/              # REST 接口（原 30 条 + 认证 + 指标定义 + 自定义开关）
│       ├── datasources/      # DataSource 端口 + 四适配器 + Manager（按账户缓存）
│       ├── bindings/         # 共享绑定目标解析（指标绑定与开关控制复用）
│       ├── metrics/          # 配置驱动语义指标注册表（DB 缓存 TTL60s）
│       ├── switches/         # 系统分类目录（10 类）
│       ├── db/ models/       # SQLAlchemy ORM 与建表/迁移
│       ├── repositories/     # owner_id 由认证注入的数据访问层
│       ├── schemas/          # Pydantic DTO（camelCase 别名）
│       ├── services/         # 业务编排、认证、凭证加密、寿命推导
│       ├── middleware/       # 认证 / 统一错误信封 / 脱敏日志过滤器
│       └── utils/            # 时间、日期、脱敏工具
└── frontend/
    └── src/
        ├── api/ hooks/ store/  # 请求层与状态
        ├── components/         # layout / common / charts / 业务组件
        ├── pages/              # 六个页面
        ├── theme/              # Design Token 三层同源
        └── types/              # API 类型契约
```

## 环境变量

| 键 | 默认值 | 说明 |
|---|---|---|
| `DATA_SOURCE_MODE` | `auto` | auto / cloud / lan / manual / simulation |
| `DB_PATH` | `./data/smart_aquarium.db` | 相对路径基于项目根 |
| `TARGET_TEMP_MIN` / `MAX` | 23 / 24 | 目标水温带 °C |
| `SIM_SEED` | 42 | 仿真随机种子（固定可复现） |
| `PROBE_INTERVAL_SEC` | 10 | 后台探活间隔 |
| `DEGRADE_AFTER_FAILURES` | 2 | 连续失败降级阈值 |
| `API_HOST` / `API_PORT` | 127.0.0.1 / 8000 | 服务监听 |
| `LOG_LEVEL` | INFO | 日志级别 |
| `ALLOWED_ORIGINS` | localhost,127.0.0.1 | CORS 允许来源（逗号分隔，生产填域名） |
| `JWT_SECRET` | 空→自动生成 | JWT HS256 签名密钥（写入 .env 0600） |
| `CREDENTIAL_MASTER_KEY` | 空→自动生成 | Fernet 主密钥，加密各账户凭证 |
| `ALLOW_REGISTRATION` | true | 是否开放注册 |
| `BOOTSTRAP_ADMIN_EMAIL` / `BOOTSTRAP_ADMIN_PASSWORD` | admin@local / 空 | 首个管理员账户（密码留空则首个注册者引导） |
| `MIJIA_*` / `MIIO_DEVICES_JSON` | 空 | 旧版凭证（首次启动导入 bootstrap 账户后建议清理） |

## 指标绑定（室内 / 室外温湿度）

系统内置语义指标注册表（鱼缸水温、pH、TDS、室内温度/湿度、室外温度/湿度、设备功率/耗电），通过 `GET /api/metrics/dictionary` 下发前端，前端仅在接口失败时使用内置兜底常量。

在「06 数据源设置 → 10 指标绑定」中：

1. 选择语义指标（如「室内温度」）。
2. 通过「数据来源 → 设备 → 属性」三级级联选择米家云端/局域网设备的真实属性，或选择仿真虚拟属性。
3. 必要时填写缩放系数与偏移（如 °F→°C），设置优先级与「设为首选」。
4. 同一语义指标按「首选 → 优先级 → id」尝试候选；某属性失效会自动尝试下一个，全部失败才落仿真并标记 `quality=SIMULATED`，绝不会把仿真伪装成真实数据。
5. 一个属性可以绑定到多个语义指标，界面会给出弱提示；「恢复默认绑定」可回到 7 条仿真默认绑定。

仪表盘趋势区提供「鱼缸内 / 室内 / 室外」分组 Tab，曲线颜色与名称均来自后端字典；旧 `AIR_TEMP`/`HUMIDITY` 数据会自动归入室内组，无需迁移。

指标字典由 `metric_definitions` / `metric_groups` 表驱动，可在「11 指标定义」页新增 `CUSTOM_*` 指标与自定义分组；系统定义不可删除。新增 FILTER_LIFE_PERCENT / FILTER_REMAINING_HOURS 两个耗材寿命指标，优先读米家属性 → 手动 → 维护周期推导（`quality=DERIVED`，无到期日返回 null 不伪造 0%）。所有 DTO 的 `ageSeconds` / `stale` 由后端计算，温湿度阈值 900s、寿命 86400s。

## 多账户与认证

- 双令牌：access token（15min）存前端内存，refresh token（30d）走 httpOnly Cookie；刷新页面静默换发，改密递增 `token_version` 使旧令牌全部失效。
- 数据隔离：所有仓储查询强制按 `owner_id` 过滤（由认证中间件注入），按 id 跨账户访问返回 404（不泄露存在性）；数据源管理器按账户缓存，杜绝串号。
- 认证 API：`/api/auth/{register,login,refresh,logout,me,change-password,csrf}`。除 health 外所有接口需 Bearer 认证。
- 凭证归属：每个账户的米家凭证经 Fernet 加密存入 `user_credentials`，只回显 `savedKeys` 键名；主密钥仅在根 `.env`。

## 自定义智能开关

「05 设备控制」页支持用户自定义增删、命名、分类、选图标与排序的开关，每个开关绑定一个云端 did 或局域网设备（只存 `config_ref` 引用名）：

- **SWITCH 开关**：二态按钮 + 二次确认；**LEVEL 档位**：如水泵二档，下拉选择后下发 `SET_LEVEL + value`；**GAUGE 量表**：如滤芯寿命，只读进度条/倒计时，下发控制返回 1001。
- 10 类系统分类表驱动（鱼缸插座/开关/米家灯/水泵/加热棒/氧气泵/风扇/滤芯寿命等），可扩展 `CUSTOM_*`；未知图标回退 power。
- **无凭证隐藏**：无米家凭证时开关列表为空、选项接口返回空、页面显示「未配置数据源 / 前往设置」引导，**不展示仿真占位设备**；状态回读失败显示 UNKNOWN，绝不填仿真值。
- API：`/api/custom-switches/{...}`（旧 `/api/switches` 仅兼容别名）。

## 领域模型：类型化事件（加鱼 / 换水 / 时间线）

采用领域建模思路，把「周期任务打卡」与「一次性领域事件」分离，事件字段全部类型化、库层约束，不再塞进无 schema 的 JSON：

- **Tank 聚合**：每账户自动创建唯一默认缸（`/api/tanks`），记录容积、建缸日、目标温度/pH/TDS 带；换水比例 = 水量 / 缸容。
- **加鱼事件 `livestock_events`**（`/api/livestock-events`）：`eventType`(加鱼/移出/死亡/转移/生病/康复)、品种、数量、单尾体长 cm、单价、日期、原因。ADD 同事务联动 `creatures`（同名同分类累加，否则新建）；减鱼超过档案数返回 409。
- **换水事件 `water_change_events`**（`/api/water-changes`）：水量 L、水源（自来水/RO/矿泉水/困水/去离子）、水温、是否除氯+产品、添加剂、换水前后 pH/TDS。超缸容 2 倍返回 409 3002 需二次确认；自来水未除氯给 warning 不阻断。
- **统一时间线**（`/api/timeline`）：应用层归并生物/换水/维护/读数，倒序游标分页；旧的 `metadata_json` 记录迁移后仍可读，未解析项标注「历史记录（未结构化）」。
- **幂等**：所有事件 POST 带 `clientRequestId`，重复提交返回已存在记录。
- **旧数据迁移**：启动时若 `event_migration_version<1` 先备份 db，再按 `clientRequestId=legacy-{logId}` 把旧 `metadata_json` 搬入类型化事件表（幂等，失败保留原记录并标记 legacy）。
- 前端：生物页「加鱼记录」、鱼缸页「缸体设置 / 换水记录 / 最近动态」、维护中心「快捷记录（换水/加鱼）」、仪表盘「最近动态」均走类型化事件；移动端底部抽屉、数字键盘、单位后缀。

## 运行测试

```bash
cd backend
pip install -r requirements-dev.txt
python -m pytest -q

cd ../frontend
npm run build
```

## 常见问题

**Q：启动后页面显示「演示模式」？**
A：说明未配置米家凭证或可选依赖未安装，这是预期行为。在「06 数据源设置」按账户填入凭证并点击「测试连接」即可切换。

**Q：设备页为什么是空的？**
A：v1.2 契约规定无凭证时隐藏设备卡片、不做仿真占位。配置真实凭证后可通过「新增开关」或「导入设备」创建开关。趋势图仿真历史数据仍保留作为数据演示。

**Q：如何新增账户？数据会串吗？**
A：登录页点击「注册」即可。所有数据按 owner_id 隔离，跨账户按 id 访问返回 404，绝不会串号。

**Q：趋势图没有数据？**
A：仿真源默认生成近 30 天、每日 4 个采样点；若手动切换区间为 7 天，请确认筛选条件。至少 2 条记录才会出图。

**Q：删除记录提示冲突？**
A：系统只允许删除手动录入的记录，仿真/真实来源记录只读，避免误删历史数据。

**Q：数据库文件在哪里？**
A：`data/smart_aquarium.db`，已加入 `.gitignore`，重启后数据保留。

**Q：如何开启局域网访问？**
A：把 `API_HOST` 改为 `0.0.0.0`，并参考 `docs/DEPLOYMENT.md` 做好网络隔离。
