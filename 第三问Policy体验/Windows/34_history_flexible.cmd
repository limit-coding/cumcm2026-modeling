@echo off
call "%~dp0_run.cmd" --policy history_flexible %*
exit /b %errorlevel%
