@echo off
cd /d "%~dp0"
where py >nul 2>nul
if errorlevel 1 (
 python setup_env.py --run %*
) else (
 py -3 setup_env.py --run %*
)
set "status=%errorlevel%"
pause
exit /b %status%
