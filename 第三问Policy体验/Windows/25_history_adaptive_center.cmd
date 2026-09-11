@echo off
call "%~dp0_run.cmd" --policy history_adaptive_center %*
exit /b %errorlevel%
