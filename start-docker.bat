@echo off
setlocal EnableDelayedExpansion
title ASHA Talk - Docker One-Click Launcher

REM 1. Switch to project root directory (handles paths with spaces)
cd /d "%~dp0"
if errorlevel 1 (
    echo [ERROR] Could not switch to project directory: "%~dp0"
    pause
    exit /b 1
)

echo ========================================================
echo   ASHA Talk - Voice-First Maternal Healthcare Assistant
echo   Docker One-Click Launcher
echo ========================================================
echo Working directory: "%cd%"
echo.

REM 2. Check whether Docker CLI is installed
where docker >nul 2>nul
if errorlevel 1 (
    echo [ERROR] Docker CLI is not installed or not in PATH.
    echo Please install Docker Desktop for Windows from:
    echo   https://www.docker.com/products/docker-desktop/
    echo Or use start.bat to run ASHA Talk directly with Python.
    pause
    exit /b 1
)
echo [OK] Docker CLI found.

REM 3. Check whether Docker Engine is running; launch Docker Desktop if needed
docker info >nul 2>nul
if not errorlevel 1 goto docker_ready

echo [INFO] Docker Engine is not running. Attempting to launch Docker Desktop...
if exist "%LOCALAPPDATA%\Programs\DockerDesktop\Docker Desktop.exe" (
    start "" "%LOCALAPPDATA%\Programs\DockerDesktop\Docker Desktop.exe"
) else if exist "C:\Program Files\Docker\Docker\Docker Desktop.exe" (
    start "" "C:\Program Files\Docker\Docker\Docker Desktop.exe"
) else (
    docker desktop start >nul 2>nul
)

echo [WAIT] Waiting up to 90 seconds for Docker Engine to become ready...
set /a WAIT_COUNT=0
:wait_docker
ping -n 4 127.0.0.1 >nul
docker info >nul 2>nul
if not errorlevel 1 goto docker_ready
set /a WAIT_COUNT+=3
if !WAIT_COUNT! geq 90 (
    echo [ERROR] Timed out waiting for Docker Engine.
    echo Please open Docker Desktop manually, wait until it says "Engine running", and run start-docker.bat again.
    pause
    exit /b 1
)
goto wait_docker

:docker_ready
echo [OK] Docker Engine is running.

REM 4. Check for port 8000 conflicts from non-Docker processes
netstat -ano | findstr ":8000 " | findstr "LISTENING" >nul 2>nul
if errorlevel 1 goto port_ok

docker compose ps --status running 2>nul | findstr "8000" >nul 2>nul
if not errorlevel 1 goto port_ok

echo [WARN] Port 8000 is currently occupied by another process.
echo [INFO] Checking for a conflicting local Python ASHA Talk server on port 8000...
powershell -NoProfile -Command "Get-NetTCPConnection -LocalPort 8000 -State Listen -ErrorAction SilentlyContinue | ForEach-Object { $p = Get-Process -Id $_.OwningProcess -ErrorAction SilentlyContinue; if ($p -and $p.ProcessName -eq 'python') { Stop-Process -Id $p.Id -Force } }"
ping -n 2 127.0.0.1 >nul

netstat -ano | findstr ":8000 " | findstr "LISTENING" >nul 2>nul
if not errorlevel 1 (
    echo [ERROR] Port 8000 is still occupied by a non-Docker application.
    echo Please free port 8000 or set a different PORT in .env and try again.
    pause
    exit /b 1
)

:port_ok
REM 5. Build fresh image and start container (preserving existing asha_data volume)
echo.
echo [INFO] Rebuilding ASHA Talk Docker image (database volume will be preserved)...
docker compose build --no-cache
if errorlevel 1 (
    echo.
    echo [ERROR] Failed to build ASHA Talk Docker image.
    echo Check Docker Desktop status and your project files.
    pause
    exit /b 1
)

echo [INFO] Starting ASHA Talk container...
docker compose up --force-recreate -d
if errorlevel 1 (
    echo.
    echo [ERROR] Failed to start ASHA Talk with Docker Compose.
    echo Run "docker compose logs" to inspect container errors.
    pause
    exit /b 1
)

REM 6. Wait for application health check (/healthz)
echo [WAIT] Waiting for ASHA Talk to pass health check at http://localhost:8000/healthz ...
set /a HEALTH_WAIT=0
:wait_health
powershell -NoProfile -Command "try { $r = Invoke-RestMethod -Uri 'http://127.0.0.1:8000/healthz' -TimeoutSec 2; if ($r.ok) { exit 0 } else { exit 1 } } catch { exit 1 }"
if not errorlevel 1 goto app_healthy
ping -n 3 127.0.0.1 >nul
set /a HEALTH_WAIT+=2
if !HEALTH_WAIT! geq 40 (
    echo [ERROR] Container started, but health check at http://localhost:8000/healthz did not respond in time.
    echo Run "docker compose logs" to inspect container output.
    pause
    exit /b 1
)
goto wait_health

:app_healthy
echo [OK] ASHA Talk is healthy and running at http://localhost:8000
echo [INFO] Database records are safely persisted in Docker volume "asha_data".
echo [INFO] Opening ASHA Talk in your default browser...
start "" "http://localhost:8000"
echo.
echo ASHA Talk will continue running in the background.
echo To stop it safely later without losing data, run: stop-docker.bat
echo.
ping -n 4 127.0.0.1 >nul
exit /b 0
