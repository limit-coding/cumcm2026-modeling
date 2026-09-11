@echo off
call "%~dp0_run.cmd" --policy history_adaptive_no_2opt %*
exit /b %errorlevel%
