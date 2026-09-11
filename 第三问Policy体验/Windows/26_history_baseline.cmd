@echo off
call "%~dp0_run.cmd" --policy history_baseline %*
exit /b %errorlevel%
