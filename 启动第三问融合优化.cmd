@echo off
chcp 65001 >nul
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
    echo Python environment missing: .venv\Scripts\python.exe
    pause
    exit /b 1
)
".venv\Scripts\python.exe" -X utf8 "run_b3_fusion.py" %*
set "fusion_exit_code=%errorlevel%"
echo.
pause
exit /b %fusion_exit_code%
