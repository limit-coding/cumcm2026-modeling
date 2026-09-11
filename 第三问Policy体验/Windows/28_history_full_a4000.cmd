@echo off
call "%~dp0_run.cmd" --policy history_full_a4000 %*
exit /b %errorlevel%
