@echo off
chcp 65001 >nul
setlocal
cd /d "%~dp0"

echo ============================================
echo   智慧鱼缸系统 · 一键启动
echo ============================================

where python >nul 2>nul
if errorlevel 1 (
  echo [错误] 未找到 Python，请先安装 Python 3.11 及以上版本并加入 PATH。
  pause
  exit /b 1
)

if not exist ".env" (
  copy /Y ".env.example" ".env" >nul
  echo [提示] 已由 .env.example 创建空凭证 .env，系统将以演示模式启动。
)

if not exist "backend\.venv\Scripts\python.exe" (
  echo [1/4] 创建 Python 虚拟环境...
  python -m venv backend\.venv
)

echo [2/4] 安装后端依赖...
"backend\.venv\Scripts\python.exe" -m pip install -q -r backend\requirements.txt

if not exist "frontend\dist\index.html" (
  where npm >nul 2>nul
  if errorlevel 1 (
    echo [错误] 未找到 npm，无法构建前端。请安装 Node.js 18+ 后重试。
    pause
    exit /b 1
  )
  echo [3/4] 安装并构建前端...
  pushd frontend
  call npm install
  call npm run build
  popd
) else (
  echo [3/4] 前端已构建，跳过。
)

set "API_HOST=127.0.0.1"
set "API_PORT=8000"
if exist ".env" (
  for /f "usebackq tokens=1,2 delims==" %%a in (".env") do (
    if "%%a"=="API_HOST" set "API_HOST=%%b"
    if "%%a"=="API_PORT" set "API_PORT=%%b"
  )
)

echo [4/4] 启动服务 http://%API_HOST%:%API_PORT%
start "" "http://127.0.0.1:%API_PORT%"
pushd backend
"%~dp0backend\.venv\Scripts\python.exe" -m uvicorn app.main:app --host %API_HOST% --port %API_PORT%
popd

endlocal
