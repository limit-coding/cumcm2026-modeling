@echo off
call "%~dp0_run.cmd" --policy history_negative_center_60 %*
exit /b %errorlevel%
