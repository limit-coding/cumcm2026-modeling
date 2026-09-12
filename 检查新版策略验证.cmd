@echo off
chcp 65001 >nul
call "%~dp0windows_policy_validation\00_检查全部策略.cmd" %*
exit /b %errorlevel%
