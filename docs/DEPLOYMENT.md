# 部署与安全说明

## 一、Docker 一键部署（推荐）

```bash
# 1. 准备环境变量（凭证只写这里，绝不打进镜像）
cp .env.example .env
# 编辑 .env：设置 API_HOST=0.0.0.0、ALLOWED_ORIGINS=https://你的域名、米家凭证等

# 2. 构建并后台启动
docker compose up -d --build

# 3. 验证
curl http://127.0.0.1:8000/api/health      # {"ok":true}
docker compose ps                          # STATUS 应为 healthy
docker compose logs -f smart-aquarium
```

- 宿主端口由 `.env` 的 `API_PORT` 控制（默认 8000）；容器内固定监听 8000。
- SQLite 数据通过 `${DATA_HOST_DIR:-./data}:/app/data` 卷持久化，容器重建不丢数据。
  - 宿主机路径由 `.env` 的 `DATA_HOST_DIR` 控制，默认项目内 `./data`。
  - **云服务器建议使用专用目录**，例如 `DATA_HOST_DIR=/srv/smart-aquarium/data`，避免多个应用共用 `/data` 互相覆盖，也便于整目录备份与迁移。
  - 容器内路径固定为 `/app/data`；该目录需可写（SQLite 会在同目录生成 `-wal` / `-shm` 临时文件），不要只挂载单个文件。
- 健康检查每 30 秒调用 `/api/health`，失败 3 次标记 unhealthy。
- 镜像为多阶段构建：Node 20 构建前端 → Python 3.11-slim 运行后端，镜像内**不含 `.env`、凭证、可选米家依赖与测试数据**。

云服务器安全组：开放 TCP 8000（或反代后的 80/443），来源限制为自己的 IP；若仅通过域名反代访问，安全组只放行反代服务器 IP，不直接暴露 8000 给公网。

## 二、从 Docker Hub / GHCR 拉取镜像部署

```bash
# GHCR（公开镜像可直接拉取）
docker pull ghcr.io/OWNER/smart-aquarium:latest
# 宿主机数据目录建议使用专用路径（示例 /srv/smart-aquarium/data），避免与其他应用共用 /data
docker run -d --name smart-aquarium \
  -p 8000:8000 \
  -v /srv/smart-aquarium/data:/app/data \
  --env-file .env \
  --restart unless-stopped \
  ghcr.io/OWNER/smart-aquarium:latest

# Docker Hub
docker pull OWNER/smart-aquarium:latest
```

发布镜像需要的 repository secrets（在 GitHub 仓库 Settings → Secrets and variables → Actions 中配置）：

| Secret | 获取方式 | 用途 |
|---|---|---|
| `DOCKERHUB_USERNAME` | Docker Hub 账号名 | 登录与镜像命名空间 |
| `DOCKERHUB_TOKEN` | Docker Hub → Account Settings → Security → New Access Token | 推送镜像；不要用账号密码 |

`GITHUB_TOKEN` 由 Actions 自动注入，配合 `packages: write` 权限推送 GHCR，无需手动配置。将 `OWNER` 替换为实际用户名/组织名。

## 三、域名 + HTTPS 反向代理

### Caddy（自动申请证书，最简单）

```caddyfile
fish.example.com {
    reverse_proxy 127.0.0.1:8000
}
```

### Nginx

```nginx
server {
    listen 443 ssl http2;
    server_name fish.example.com;
    ssl_certificate     /etc/letsencrypt/live/fish.example.com/fullchain.pem;
    ssl_certificate_key /etc/letsencrypt/live/fish.example.com/privkey.pem;

    location / {
        proxy_pass http://127.0.0.1:8000;
        proxy_set_header Host $host;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
    }
}
```

同时在 `.env` 设置 `ALLOWED_ORIGINS=https://fish.example.com`、`PUBLIC_BASE_URL=https://fish.example.com`。FastAPI 已托管 `frontend/dist`，非 API 路径回退 `index.html`，浏览器刷新 `/devices`、`/creatures` 等子路由不会 404。

## 四、SQLite 数据卷备份与恢复

```bash
# 备份（容器运行中亦可，SQLite WAL 下建议先短暂停服）
docker compose stop smart-aquarium
tar czf aquarium-backup-$(date +%F).tar.gz data/
docker compose start smart-aquarium

# 恢复
docker compose stop smart-aquarium
tar xzf aquarium-backup-2025-06-01.tar.gz
docker compose start smart-aquarium
```

也可使用业务接口导出结构化 JSON/CSV：

```bash
curl -o backup.json http://127.0.0.1:8000/api/export?format=json
curl -o backup.csv  http://127.0.0.1:8000/api/export?format=csv
```

导出内容**不含任何凭证**。

---

## 五、裸机部署形态

若需局域网内其他设备访问：

1. 在项目根 `.env` 设置 `API_HOST=0.0.0.0`。
2. 使用 `python -m uvicorn app.main:app --host 0.0.0.0 --port 8000` 启动。
3. **务必**将鱼缸设备置于独立 IoT VLAN，禁止从该 VLAN 访问主机其他服务。
4. 公网暴露必须配置 HTTPS 反向代理；系统**已内置账户鉴权**（bcrypt + JWT 双令牌），但仍建议再叠加网络层访问控制。

## 认证与安全密钥

| 键 | 说明 |
|---|---|
| `JWT_SECRET` | JWT HS256 签名密钥；留空首次启动自动生成写入 `.env`（0600）。生产建议显式配置为强随机值 |
| `CREDENTIAL_MASTER_KEY` | Fernet 主密钥，加密各账户凭证；**务必备份**，丢失后无法解密已存凭证 |
| `BOOTSTRAP_ADMIN_EMAIL` / `BOOTSTRAP_ADMIN_PASSWORD` | 首个管理员账户；密码留空则开放首个注册者成为 bootstrap |
| `ALLOW_REGISTRATION` | 生产环境可设为 `false` 关闭公开注册，仅用 bootstrap 账户 |

密钥轮换：更新 `CREDENTIAL_MASTER_KEY` 时需用旧密钥解密后以新密钥重写（支持 `key_version`），否则历史凭证不可读。JWT 密钥轮换会使所有现存令牌失效，用户需重新登录。

## 凭证安全

| 规则 | 实现 |
|---|---|
| 存储位置 | 米家凭证经 Fernet 加密后按账户存入 `user_credentials` 表（**非 `.env`**），由 `PUT /api/datasource/credentials` 写入 |
| 主密钥 | `CREDENTIAL_MASTER_KEY` 只在项目根 `.env`（权限 0600），通过 `env_file` 注入容器，绝不进镜像 |
| 密文入库 | 数据库只存密文 + `savedKeys` 键名数组；ORM 无明文凭证字段；`devices.config_ref` 仅为引用名 |
| 不写日志 | `middleware/errors.py` 的 `SensitiveDataFilter` 统一脱敏所有日志 |
| 不回显 | 保存接口只返回 `savedKeys`；测试连接 detail 经 `redact.py` 处理为 `****尾4位` |
| 旧凭证迁移 | 旧版 `.env` 的 `MIJIA_*` 会在首次启动一次性导入 bootstrap 账户，导入后请手工从 `.env` 删除明文 |
| 不进版本库 | `.gitignore` 忽略 `.env`、`.env.local`、`data/*.db*` |

上线前检查清单：

```bash
# 仓库中不应出现真实凭证或主密钥
grep -R "MIJIA_SERVICE_TOKEN=[^[:space:]]" --include="*.py" --include="*.ts" --include="*.tsx" .
grep -R "CREDENTIAL_MASTER_KEY=[^[:space:]]" --include="*.py" --include="*.ts" --include="*.tsx" .

# .env 不应被 git 跟踪
git status --short | grep -i "\.env$" || echo "安全：.env 未被跟踪"

# 数据库文件不应被跟踪（凭证密文在其中）
git status --short | grep -i "\.db" || echo "安全：数据库未被跟踪"
```

## 网络隔离建议

```text
[互联网] ──X── [IoT VLAN: 米家云/局域网设备]
                       │ 仅允许主机单一 IP 的 80/443
                       ▼
                  [本机 127.0.0.1:8000]
```

- 米家设备、智能插座、温湿度计全部放入 IoT VLAN。
- 主机防火墙仅放行来自 IoT VLAN 的必要端口；若必须公网暴露，请改用非默认端口并配合 fail2ban / 防火墙白名单。
- `MIIO_DEVICES_JSON` 中的设备建议 DHCP 静态分配或保留地址，避免 IP 漂移。
- 不要在公网直接暴露 8000 管理端口，优先走 HTTPS 反代 +域名；`.env` 文件权限设为 600（`chmod 600 .env`），仅部署账号可读。
- 服务器上的凭证注入方式：把本地 `.env` 通过 `scp` 传到服务器项目根目录，docker compose 通过 `env_file: .env` 读取；**绝不要**用 `docker build --build-arg` 或 `docker commit` 把凭证写进镜像。

## 局域网 / 公网访问安全建议清单

- [ ] IoT 设备与业务网络隔离，米家设备不可主动访问主机其他端口
- [ ] 公网仅开放 80/443，8000 仅对反代服务器或本地回环开放
- [ ] 使用非默认端口 + 防火墙白名单（如确需直连管理端口）
- [ ] `.env` 权限 0600，且不在任何镜像层、日志、git 仓库中出现
- [ ] 定期轮换米家 serviceToken 与 miIO token

## 数据持久化

- SQLite 文件：`data/smart_aquarium.db`。
- 建表：`Base.metadata.create_all`，幂等；不引入 Alembic。
- 预置数据：通过 `app_settings.seed_version` 标记保证幂等，重复启动不产生重复条目。
- 备份：`GET /api/export?format=json` 或 `?format=csv`，导出内容包含 `version` 与 `exportedAt`，且**不含任何凭证**。

## 真实接入检查清单

- [ ] 已安装 `backend/requirements-optional.txt` 中的可选依赖。
- [ ] `.env` 已填写米家云端四项凭证，或 `MIIO_DEVICES_JSON` 已填写设备数组。
- [ ] 「06 数据源设置」页测试连接显示成功且脱敏信息符合预期。
- [ ] 顶栏徽标从「演示模式 · 仿真数据」切换为真实来源。
- [ ] 设备控制返回 `simulated=false`。
- [ ] 确认水温来源为缸内探头而非室温（当前实现中米家提供环境温度 `AIR_TEMP`，缸内水温以手动录入与仿真为主）。

## 故障排查

| 现象 | 处理 |
|---|---|
| 顶栏一直是演示模式 | 检查凭证是否填写完整、可选依赖是否安装；点击「重新探测」 |
| 真实源 30 秒内自动降级 | 查看 `/api/status` 的 `degradedReason`（已脱敏），检查网络或 token 是否过期 |
| 设备控制失败 | 查看返回 message；miIO 设备可能离线或 token 错误 |
| 前端空白 | 确认 `frontend/dist/index.html` 存在；执行 `npm run build` 后重启后端 |
| 端口被占用 | 修改 `.env` 中的 `API_PORT` 并同步前端 `vite.config.ts` proxy 目标 |
