@echo off
call "%~dp0_run.cmd" --policy history_full_a1600 %*
exit /b %errorlevel%
