@echo off
chcp 65001 >nul
call "%~dp0windows_policy_validation\启动策略菜单.cmd" %*
exit /b %errorlevel%
