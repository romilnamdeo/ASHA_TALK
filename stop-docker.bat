@echo off
title ASHA Talk - Safe Docker Stop
cd /d "%~dp0"

echo ========================================================
echo   ASHA Talk - Stopping Docker Container Safely
echo ========================================================
echo.

where docker >nul 2>nul
if %errorlevel% neq 0 (
    echo [ERROR] Docker CLI is not installed or not in PATH.
    pause
    exit /b 1
)

echo [INFO] Stopping ASHA Talk container (preserving database volume)...
docker compose down
if %errorlevel% neq 0 (
    echo [ERROR] Could not stop container cleanly. Is Docker Desktop running?
    pause
    exit /b 1
)

echo.
echo [OK] ASHA Talk container stopped.
echo [OK] Your SQLite database volume (asha_data) has been preserved.
echo      Run start-docker.bat anytime to resume with all records intact.
echo.
pause
