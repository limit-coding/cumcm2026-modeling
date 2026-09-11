@echo off
call "%~dp0_run.cmd" --policy history_full_a800 %*
exit /b %errorlevel%
