@echo off
chcp 65001 >nul
call "%~dp0第三问Policy体验\Windows\72_github_guarded_all.cmd" %*
exit /b %errorlevel%
