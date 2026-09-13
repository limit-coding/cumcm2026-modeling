@echo off
chcp 65001 >nul
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
    echo Missing .venv\Scripts\python.exe - prepare the environment first.
    pause
    exit /b 1
)
".venv\Scripts\python.exe" -B -X utf8 run_official_single.py --mode formal --question 4
set "single_exit_code=%errorlevel%"
echo.
pause
exit /b %single_exit_code%
