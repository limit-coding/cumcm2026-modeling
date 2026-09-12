@echo off
chcp 65001 >nul
call "%~dp0启动Windows.cmd" --policy rl6 %*
exit /b %errorlevel%
