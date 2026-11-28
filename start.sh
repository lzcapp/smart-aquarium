#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "$0")" && pwd)"
cd "$ROOT"

echo "============================================"
echo "  智慧鱼缸系统 · 一键启动"
echo "============================================"

if ! command -v python3 >/dev/null 2>&1; then
  echo "[错误] 未找到 python3，请先安装 Python 3.11 及以上版本。"
  exit 1
fi

if [ ! -f .env ]; then
  cp .env.example .env
  echo "[提示] 已由 .env.example 创建空凭证 .env，系统将以演示模式启动。"
fi

if [ ! -x backend/.venv/bin/python ]; then
  echo "[1/4] 创建 Python 虚拟环境..."
  python3 -m venv backend/.venv
fi

echo "[2/4] 安装后端依赖..."
backend/.venv/bin/python -m pip install -q -r backend/requirements.txt

if [ ! -f frontend/dist/index.html ]; then
  if ! command -v npm >/dev/null 2>&1; then
    echo "[错误] 未找到 npm，无法构建前端。请安装 Node.js 18+ 后重试。"
    exit 1
  fi
  echo "[3/4] 安装并构建前端..."
  (cd frontend && npm install && npm run build)
else
  echo "[3/4] 前端已构建，跳过。"
fi

# 云上裸机部署可通过环境变量覆盖绑定地址与端口
HOST="${API_HOST:-127.0.0.1}"
PORT="${API_PORT:-8000}"

echo "[4/4] 启动服务 http://${HOST}:${PORT}（绑定 ${HOST}）"
if [ "$HOST" = "127.0.0.1" ] || [ "$HOST" = "localhost" ]; then
  case "$(uname -s)" in
    Darwin) open "http://127.0.0.1:${PORT}" >/dev/null 2>&1 || true ;;
    Linux) xdg-open "http://127.0.0.1:${PORT}" >/dev/null 2>&1 || true ;;
  esac
fi

cd backend
exec .venv/bin/python -m uvicorn app.main:app --host "$HOST" --port "$PORT"
