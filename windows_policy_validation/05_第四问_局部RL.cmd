@echo off
chcp 65001 >nul
call "%~dp0Run-Windows.cmd" --policy rl4 %*
exit /b %errorlevel%
