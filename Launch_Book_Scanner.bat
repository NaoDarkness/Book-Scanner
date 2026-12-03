@echo off
title Book Scanner and Story Intelligence Suite
cd /d "%~dp0"

if not exist ".venv\Scripts\python.exe" (
    echo [ERROR] Virtual environment .venv not found in %~dp0
    pause
    exit /b 1
)

".venv\Scripts\python.exe" startup_healthcheck.py
".venv\Scripts\python.exe" gui_part1.py

if errorlevel 1 (
    echo.
    echo [CRASH DETECTED] Application exited with an error. Check traceback above.
    pause
)
