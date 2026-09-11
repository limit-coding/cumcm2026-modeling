@echo off
call "%~dp0_run.cmd" --policy github_region %*
exit /b %errorlevel%
