@echo off
call "%~dp0_run.cmd" --policy history_share_only %*
exit /b %errorlevel%
