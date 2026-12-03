@echo off
cd /d "%~dp0"
where py >nul 2>nul
if errorlevel 1 (
    python scripts\demo_local.py
) else (
    py -3 scripts\demo_local.py
)
pause
