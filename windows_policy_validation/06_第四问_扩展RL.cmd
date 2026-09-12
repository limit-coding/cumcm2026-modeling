@echo off
chcp 65001 >nul
call "%~dp0Run-Windows.cmd" --policy rl6 %*
exit /b %errorlevel%
