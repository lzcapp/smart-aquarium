# ============================================================
# 智慧鱼缸系统 · 多阶段 Docker 镜像
# Stage 1 构建前端静态资源；Stage 2 仅保留运行时与 Python 必装依赖
# 镜像内不含 .env、任何凭证或可选米家依赖（可按需自行安装）
# ============================================================

FROM node:20-alpine AS frontend-builder
WORKDIR /frontend
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci
COPY frontend/ ./
RUN npm run build

FROM python:3.11-slim AS runtime
ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /app

# 仅安装必装依赖；可选真实米家依赖不强制进入镜像
COPY backend/requirements.txt ./requirements.txt
RUN pip install --no-cache-dir -r requirements.txt

# 后端代码与构建好的前端产物（与 app/config.py 的 PROJECT_ROOT 推导一致）
COPY backend/app ./app
COPY --from=frontend-builder /frontend/dist ./frontend/dist
RUN mkdir -p /app/data

EXPOSE 8000

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
