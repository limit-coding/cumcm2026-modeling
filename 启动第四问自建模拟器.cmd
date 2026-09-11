@echo off
chcp 65001 >nul
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
    echo Python environment missing: .venv\Scripts\python.exe
    pause
    exit /b 1
)
".venv\Scripts\python.exe" -X utf8 "run_b4_local.py" %*
set "b4_exit_code=%errorlevel%"
echo.
pause
exit /b %b4_exit_code%
