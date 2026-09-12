@echo off
chcp 65001 >nul
call "%~dp0Run-Windows.cmd" --check-all %*
exit /b %errorlevel%
