@echo off
call "%~dp0_run.cmd" --policy history_sector_only %*
exit /b %errorlevel%
