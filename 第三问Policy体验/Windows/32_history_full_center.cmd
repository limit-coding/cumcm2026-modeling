@echo off
call "%~dp0_run.cmd" --policy history_full_center %*
exit /b %errorlevel%
