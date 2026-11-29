@echo off
title ASHA Talk - Voice-First Maternal Healthcare Assistant
echo ========================================================
echo   ASHA Talk - Starting Local Server
echo ========================================================

where python >nul 2>nul
if %errorlevel% neq 0 (
    echo [ERROR] Python 3.10+ is not installed or not in PATH.
    echo Please install Python from https://www.python.org/downloads/
    pause
    exit /b 1
)

echo [OK] Python found.
echo Starting ASHA Talk at http://localhost:8000
echo Opening web browser...
start http://localhost:8000
echo Press Ctrl+C to stop the server.
echo.
python backend/server.py
pause
