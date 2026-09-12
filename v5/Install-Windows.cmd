@echo off
cd /d "%~dp0"
where py >nul 2>nul
if errorlevel 1 (
 python setup_env.py %*
) else (
 py -3 setup_env.py %*
)
set "status=%errorlevel%"
pause
exit /b %status%
