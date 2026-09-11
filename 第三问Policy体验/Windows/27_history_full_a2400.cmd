@echo off
call "%~dp0_run.cmd" --policy history_full_a2400 %*
exit /b %errorlevel%
