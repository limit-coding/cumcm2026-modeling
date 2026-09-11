@echo off
call "%~dp0_run.cmd" --policy grid_reverse %*
exit /b %errorlevel%
