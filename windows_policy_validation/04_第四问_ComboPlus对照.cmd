@echo off
chcp 65001 >nul
call "%~dp0Run-Windows.cmd" --policy combo35 %*
exit /b %errorlevel%
