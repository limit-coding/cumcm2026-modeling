@echo off
call "%~dp0_run.cmd" --policy history_rotation_only %*
exit /b %errorlevel%
