@echo off
call "%~dp0_run.cmd" --policy github_center %*
exit /b %errorlevel%
