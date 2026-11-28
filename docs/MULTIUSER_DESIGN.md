# 多账户注册与账户级数据隔离设计（MULTIUSER DESIGN v1.0）

> 架构师：高见远（Gao）· 用户原话：「按账户配置，可注册用户」· 本次交付前必须处理
> 性质：对 `ARCHITECTURE.md` 的**架构级升级**，并与 `METRIC_BINDING_DESIGN.md` v1.2、`DEVICE_SWITCH_DESIGN.md` v1.2 合并为最终版；三份文档互相引用。
> 不变约束：SQLite、API 信封 `{code,data,message}`、camelCase、仿真绝不伪装真实、档位/寿命/新鲜度三项、无凭证隐藏设备卡片、深色编辑风 + 移动端、Docker/CI 交付物不变。
> **关联**：氨氮/亚硝酸盐、健康分、周报、异常检测、维护记录见 `docs/INSIGHT_FEATURES_DESIGN.md`。

---

## 0. 核心取舍摘要

| 冲突点 | 结论 | 理由 |
|---|---|---|
| 认证机制 | **bcrypt 密码哈希 + JWT（HS256）双令牌**：access token 内存持有、refresh token httpOnly Cookie；登录/注册/登出/改密全套 | 本地 SQLite 部署无需外部 IdP；双令牌兼顾安全与无感续期 |
| owner_id | 从写死 `1` 改为**真实 user_id**，由 `get_current_user` 依赖注入，所有仓储强制过滤 | 防止按 id 直接访问跨账户资源 |
| 米家凭证归属 | **每账户一张加密配置表 `user_credentials`，Fernet 加密，主密钥来自 `.env`** | 多账户下全局 `.env` 失效；每账户独立 `.env` 在容器/多进程与轮换上更脆弱；加密表可事务化、可审计、可轮换 |
| 设备/指标绑定 | 均带 owner_id，选项接口只返回当前账户已配置真实来源的设备；无凭证返回空 | 与 v1.2「无凭证隐藏」一致 |
| 已有库迁移 | **自动创建默认账户并承接 owner_id=1 的全部数据**，不要求重建 | 零数据丢失；密码由 `.env` 指定或首次登录强制改密 |
| 种子数据 | 默认账户仅种子鱼只/维护/趋势演示数据；**不种子任何设备开关** | 用户已明确无凭证不展示设备占位 |

---

## 1. 认证机制

### 1.1 新增依赖包（追加到 `backend/requirements.txt`）

```
bcrypt>=4.1                     密码哈希
PyJWT>=2.8                      JWT 签发/校验
email-validator>=2.1            注册邮箱校验
```
> 不引入 fastapi-users / Auth0 / Redis：单进程 SQLite 自建最小实现即可，避免过度依赖。

### 1.2 用户表与会话

**表 `users`（新增 `backend/app/models/user.py`）**

| 字段 | 类型 | 约束 |
|---|---|---|
| id | INTEGER | PK AUTOINCREMENT（即新的 owner_id） |
| email | VARCHAR(120) | NOT NULL UNIQUE，小写归一 |
| display_name | VARCHAR(80) | NOT NULL |
| password_hash | VARCHAR(120) | NOT NULL，bcrypt（rounds=12） |
| is_active | BOOLEAN | NOT NULL DEFAULT 1 |
| is_bootstrap | BOOLEAN | NOT NULL DEFAULT 0，迁移承接账户标记 |
| must_change_password | BOOLEAN | NOT NULL DEFAULT 0 |
| created_at / last_login_at | TEXT(32) | — |

**令牌**：JWT HS256，`sub=user.id`、`exp`；access 15 分钟、refresh 30 天。
- `JWT_SECRET` 必须从 `.env` 读取（≥32 字节随机串），缺失时**拒绝启动**（与演示降级不同，安全配置不可降级）。
- access token：前端存在 zustand 内存，axios 拦截器加 `Authorization: Bearer <token>`；刷新页面后由 refresh 静默换发。
- refresh token：`httpOnly; Secure(https 时); SameSite=Lax; Path=/api/auth/refresh` Cookie，前端 JS 不可读。
- 登出：清除 Cookie + 前端内存；服务端维护 `token_version` 字段（users 表），改密后递增使旧 token 失效（无需黑名单表）。
- CSRF：SameSite=Lax + 写操作要求 `X-CSRF-Token` 头（值由 `/api/auth/csrf` 下发，存在非 httpOnly Cookie，前端读取后回传），P1 可先依赖 SameSite。

### 1.3 首个账户引导

- 启动时若 `users` 表为空：
  - 若 `.env` 有 `BOOTSTRAP_ADMIN_EMAIL` / `BOOTSTRAP_ADMIN_PASSWORD` → 自动创建管理员账户；
  - 否则开放 `/api/auth/register`，**第一个注册者自动成为 bootstrap 账户**（承接 owner_id=1 历史数据，见第 5 节）。
- 之后注册按 `ALLOW_REGISTRATION=true`（默认 true）开放；可在设置中关闭。
- 密码规则：≥8 位、含字母与数字；bcrypt 哈希永不回显；登录失败统一返回「账号或密码错误」防枚举。

### 1.4 认证 API（编号接续增量设计 58 起）

| # | 方法 | 路径 | 请求体 | 响应 `data` | 状态码 |
|---|---|---|---|---|---|
| 58 | POST | `/api/auth/register` | `{email,password,displayName}` | `{user: UserDTO, accessToken}` + refresh Cookie | 201 / 400 / 409 |
| 59 | POST | `/api/auth/login` | `{email,password}` | `{user, accessToken, mustChangePassword}` | 200 / 401 |
| 60 | POST | `/api/auth/refresh` | Cookie（无 body） | `{accessToken}` | 200 / 401 |
| 61 | POST | `/api/auth/logout` | — | `{ok:true}` 并清 Cookie | 200 |
| 62 | GET | `/api/auth/me` | — | `UserDTO` | 200 / 401 |
| 63 | POST | `/api/auth/change-password` | `{oldPassword,newPassword}` | `{ok:true}` | 200 / 400 / 401 |
| 64 | GET | `/api/auth/csrf` | — | `{csrfToken}` | 200 |

`UserDTO`：`{id,email,displayName,isBootstrap,mustChangePassword,createdAt}`，**绝不含 password_hash**。

---

## 2. 账户级数据隔离（最关键的改造）

### 2.1 仓储层统一注入 owner_id

当前 `BaseRepository` 有 `owner_id = 1` 类属性，必须改为实例属性：

```python
class BaseRepository(Generic[T]):
    def __init__(self, db: Session, owner_id: int) -> None:
        self.db = db
        self.owner_id = owner_id          # 从 get_current_user 注入，禁止默认值 1

    def _base_query(self):
        return select(self.model).where(self.model.owner_id == self.owner_id)
```

- 所有 `get/list/create/update/delete` 必须带 `owner_id` 条件；`get(id)` 查不到即抛 `NotFoundError(404)`，**不区分"不存在"与"不属于你"**。
- 禁止 API 请求体接收 `owner_id`（Pydantic DTO 不含该字段）；即便客户端伪造也被依赖层覆盖。
- 批量接口（`/api/custom-switches/reorder`、`/batch`）先用 owner 过滤 id 集合，非法 id 直接 404，不静默跳过。

### 2.2 依赖注入改造

```python
def get_current_user(
    token: str = Depends(oauth2_scheme),
    db: Session = Depends(get_db),
) -> User: ...

def get_db_for_user(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Session: ...
```

- `get_db` 与 `get_current_user` 组合成 `get_user_db`，所有业务路由依赖它。
- 免认证白名单：`GET /api/health`、所有 `/api/auth/*`。
- `DataSourceManager` 单例改为**按用户缓存**：`get_manager(user_id)` → `dict[int, DataSourceManager]`，登录/凭证变更时失效该用户实例。绝不能让 A 用户的 active source 影响 B 用户。
- `SettingRepo` 读写键全部按 owner 过滤，`seed_version` 等标记也按账户独立。

### 2.3 涉及文件（全部需改）

`backend/app/api/deps.py`（新增认证依赖）、`backend/app/repositories/base.py` 及其 5 个子类、`backend/app/api/{dashboard,creatures,maintenance,readings,devices,custom-switches,datasource,settings,export}.py`、`backend/app/services/*.py`（构造函数接收 owner_id）、`backend/app/datasources/manager.py`（按用户缓存）、`backend/app/middleware/errors.py`（401/403 错误码 6001/6002）。

---

## 3. 米家凭证归属（最大冲突的方案）

### 3.1 方案取舍

| 方案 | 评价 |
|---|---|
| 全局项目根 `.env` | ❌ 多账户完全失效，A 的凭证被 B 使用 |
| 每账户独立 `.env` 文件（0600） | ⚠️ 可行但容器临时卷、文件权限、轮换、备份都更复杂，且无法事务化与审计 |
| **每账户加密凭证表（选定）** | ✅ 单主密钥、可事务、可轮换、可审计；主密钥只在 `.env`，密文入库 |

**明确取舍：选定每账户加密表 + Fernet 主密钥。** 理由：SQLite 单文件部署下，数据库本身已是敏感资产，统一加密边界更易运维；`.env` 只保留一个 `CREDENTIAL_MASTER_KEY`，不随账户增长；凭证写入与用户删除可放在同一事务；轮换只需按 `key_version` 批量重加密。

### 3.2 数据模型

**表 `user_credentials`（新增 `backend/app/models/user_credential.py`）**

| 字段 | 类型 | 说明 |
|---|---|---|
| id / owner_id | INTEGER | owner_id = user_id，唯一 `(owner_id, provider)` |
| provider | VARCHAR(16) | `CLOUD` / `LAN` |
| key_version | INTEGER | 主密钥版本，支持轮换 |
| ciphertext | TEXT | Fernet 加密后的 JSON（Base64），**绝不明文** |
| configured_keys | TEXT | 仅存键名数组 JSON（如 `["MIJIA_USER_ID","..."]`），用于展示「已配置」 |
| last_tested_at / last_error_redacted | TEXT | 测试结果与脱敏错误，不含凭证 |
| updated_at | TEXT(32) | — |

**加密流程**：`credential_service.encrypt(payload)` → Fernet(master_key) → 存 ciphertext；`decrypt()` 仅在 `DataSourceManager` 构建该用户适配器时于内存短暂持有，**不写日志、不进 DTO、不进异常 message**。

### 3.3 API 行为变更

- `PUT /api/datasource/credentials`（原写 `.env`）：改为写当前账户的 `user_credentials` 行；请求体 `fields` 支持云端四件套与 `lanDevicesJson`；响应仍只返回 `{savedKeys, message}`，**不回显明文**。
- `GET /api/datasource/sources` 与 `/api/status`：只展示当前账户 `configured_keys` 布尔与脱敏状态。
- `POST /api/datasource/refresh`：解密当前账户凭证 → 重建该用户的 manager 实例。
- `.env` 中只保留 `CREDENTIAL_MASTER_KEY`、`JWT_SECRET`、`BOOTSTRAP_*`、`ALLOW_REGISTRATION` 等非账户级配置；旧版账户凭证若已写在 `.env`，迁移时**一次性导入到默认账户的加密表并提示用户从 .env 删除**（不自动删除，避免误删用户配置）。
- 删除账户：同事务删除该用户所有业务表行与 `user_credentials`。

---

## 4. 设备/指标绑定的账户归属

- `custom_switches`、`metric_bindings`、`metric_definitions`、`metric_groups`、`switch_categories`、`devices` 全部按 `owner_id` 过滤（前两者已有字段，v1.2 起 owner_id 即 user_id）。
- `/api/custom-switches/options` 与 `/api/metric-bindings/options`：
  1. 先取当前账户的 `user_credentials` 判断是否有真实来源；
  2. 无凭证 → 返回 `sources: []`，**不列仿真虚拟设备**（与 v1.2 一致）；
  3. 有凭证 → 仅从该账户的 Cloud/LAN 适配器发现设备，按 owner 过滤后返回。
- GAUGE 卡绑定 `gauge_metric_key` 时，指标定义也按当前账户查；跨账户 key 返回 404。
- 绑定的 `set-primary`/`reorder`/`batch` 全部在 owner 范围内事务执行。

---

## 5. 迁移兼容（已有单用户库）

**策略：自动创建默认账户承接 owner_id=1，不要求重建。**

步骤（在 `db/init_db.py` 启动时按序、幂等执行）：
1. 建 `users`、`user_credentials` 新表（`create_all`）。
2. 现有列 `readings.property_key`、`readings.binding_id` 的 `PRAGMA + ALTER TABLE` 迁移（沿用 v1.2 方案）。
3. 若 `users` 为空：
   - 用 `.env` 的 `BOOTSTRAP_ADMIN_EMAIL`（默认 `admin@local`）与 `BOOTSTRAP_ADMIN_PASSWORD` 创建账户；未设密码时生成随机密码并**仅在控制台打印一次**，同时置 `must_change_password=true`；
   - 该账户 `is_bootstrap=true`，所有历史 `owner_id=1` 行自然归它（无需 UPDATE）；
   - `.env` 中若存在旧米家四件套/`MIIO_DEVICES_JSON`，一次性加密导入该账户 `user_credentials`，`configured_keys` 标记后提示用户手工清理 `.env`。
4. 若 `users` 非空：跳过迁移，新注册用户从新 id 开始，互不干扰。
5. `seed_version` 等设置键按 owner 读取；bootstrap 账户沿用历史值，新账户走自己的种子流程。

**风险与兜底**：迁移前自动备份 `data/smart_aquarium.db` 为 `data/backup_pre_multiuser_<ts>.db`（纳入 .gitignore）；失败时回滚事务并拒绝启动，给出中文错误说明。

---

## 6. 前端增量

| 状态 | 文件 | 职责 |
|---|---|---|
| 🆕 | `frontend/src/pages/LoginPage.tsx` | 登录表单 + 首账户引导 |
| 🆕 | `frontend/src/pages/RegisterPage.tsx` | 注册表单（邮箱/昵称/密码） |
| 🆕 | `frontend/src/components/layout/AccountMenu.tsx` | 顶栏账户菜单：昵称、改密、登出 |
| 🆕 | `frontend/src/components/common/RequireAuth.tsx` | 路由守卫：未登录跳 `/login`，记录来源路径 |
| 🆕 | `frontend/src/components/common/ChangePasswordDialog.tsx` | 改密弹窗 |
| 🆕 | `frontend/src/api/auth.ts` | 登录/注册/刷新/登出/me/改密/csrf 封装 |
| 🆕 | `frontend/src/store/useAuthStore.ts` | zustand：user、accessToken（内存）、login/logout/refresh |
| ✏️ | `frontend/src/api/client.ts` | 请求拦截器注入 Bearer + CSRF；401 自动 refresh 一次后重试；失败跳登录 |
| ✏️ | `frontend/src/router/index.tsx` | 增加 `/login`、`/register` 公开路由，其余包在 RequireAuth 内 |
| ✏️ | `frontend/src/components/layout/TopBar.tsx` | 挂载 AccountMenu |
| ✏️ | `frontend/src/App.tsx` / `main.tsx` | 启动时 `useAuthStore.getState().bootstrap()`（静默 refresh） |

UI 保持深色编辑风：登录页居中单栏、衬线标题、细线边框、暖金主按钮；移动端全宽卡片、无横向溢出。

---

## 7. API 兼容影响总表

| 类别 | 影响 |
|---|---|
| 原 30 条 API | 全部需认证（health 除外）；请求体/响应字段不变；owner_id 由依赖注入而非请求传入；按 id 访问必须用 owner 过滤查询 |
| 指标绑定 31–54 | 同上；dictionary 按账户定义表下发；options 无凭证返回空 |
| 自定义开关 39–48、55–58 | 同上；凭证写入改加密表；无凭证不种子开关、空状态引导 |
| 新增 58–64 | 认证相关公开接口（除 me/change-password 需登录） |
| 错误码 | 新增 `6001` 未认证（401）、`6002` 无权限/跨账户（404 语义，不泄露存在性）、`6003` 凭证主密钥缺失（500） |
| 浏览器凭证 | refresh Cookie httpOnly；access 内存；不得写 localStorage |

---

## 8. 种子数据与演示边界

- 每个新账户首次登录：种子鱼只/水草（10 尾画像）、维护任务、30 天趋势演示数据（仿真，quality=SIMULATED），**按该账户 owner_id 隔离**。
- **不种子任何设备开关、不种子仿真设备绑定目标**；无凭证时设备页为空状态，绑定选项为空。
- 滤芯寿命等寿命类指标仍由维护周期推导（DERIVED），属于数据演示非设备占位，保留。

---

## 9. 增量任务（并入最终版，按依赖排序）

### U01 · 账户模型、认证与依赖注入（P0）
- 🆕 `models/user.py`、`schemas/auth.py`、`repositories/user_repo.py`、`services/auth_service.py`、`api/auth.py`、`api/deps.py`（改造）、`middleware/auth.py`
- ✏️ `requirements.txt`（bcrypt/PyJWT/email-validator）、`config.py`（JWT_SECRET/BOOTSTRAP_*）、`main.py`（中间件）、各 `__init__.py`
- 验收：注册/登录/刷新/登出/改密闭环；密码 bcrypt 不回显；未访问其他账户 id 返回 404。

### U02 · 全仓储与 API 的 owner_id 隔离（P0，依赖 U01）
- ✏️ `repositories/base.py` + 5 个子类、`api/*.py` 全部路由、`services/*.py`、`datasources/manager.py`（按用户缓存）、`middleware/errors.py`
- 验收：两个账户分别建数据，交叉 id 访问全部 404；`owner_id` 无法从请求体注入；manager 不串号。

### U03 · 账户级凭证加密与迁移（P0，依赖 U01、U02）
- 🆕 `models/user_credential.py`、`schemas/credential.py`、`services/credential_service.py`、`repositories/user_credential_repo.py`
- ✏️ `api/datasource.py`（写加密表）、`db/init_db.py`（备份+迁移）、`.env.example`（新键）、`docs/DEPLOYMENT.md`
- 验收：旧库自动承接 owner_id=1 且数据不丢；凭证密文入库、API 不回显、日志无明文；删除账户级联清理。

### U04 · 前端登录注册与账户菜单（P0，依赖 U01）
- 🆕 第 6 节 8 个新文件；✏️ `client.ts`、`router/index.tsx`、`TopBar.tsx`、`App.tsx`
- 验收：未登录跳转、刷新无感续期、改密后旧 token 失效、移动端可用、视觉一致。

### U05 · 联调与回归（P0，依赖 U02–U04）
- 🆕 `backend/tests/test_auth_and_isolation.py`；✏️ 既有测试全部补登录夹具；`docs/API.md`、`README.md`
- 验收：pytest 全绿 + build 零错误；两账户端到端隔离；无凭证仍隐藏设备卡；Docker/CI 产物不变。

依赖图：`U01 → (U02 ∥ U04) → U03 → U05`，其中 U02 与档位/寿命/新鲜度增量 I05/S01 可并行，但 U03 必须早于真实凭证联调。

---

## 10. 待明确事项

| # | 事项 | 当前处理 | 需确认 |
|---|---|---|---|
| A1 | 注册是否开放 | 默认开放，`ALLOW_REGISTRATION` 可关 | 用户是否要邀请码 |
| A2 | 首个账户密码 | .env 指定或随机生成并强制改密 | 用户偏好 |
| A3 | 主密钥轮换 | `key_version` 支持，提供一次性重加密脚本（P1） | 是否需要自动轮换 |
| A4 | 账户删除是否软删除 | v1 物理删除 + 备份数据库兜底 | 用户 |
| A5 | 每账户趋势仿真历史 | 种子保留（数据演示边界） | 若用户要求"全部仿真隐藏"需再改 |

---

**文档结束** · 架构师：高见远（Gao）· 与 `ARCHITECTURE.md`、`METRIC_BINDING_DESIGN.md` v1.2、`DEVICE_SWITCH_DESIGN.md` v1.2 共同构成最终设计；冲突处以本文档的多账户条款为准。
