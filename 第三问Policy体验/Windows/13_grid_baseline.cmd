@echo off
call "%~dp0_run.cmd" --policy grid_baseline %*
exit /b %errorlevel%
