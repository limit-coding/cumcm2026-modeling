@echo off
call "%~dp0_run.cmd" --policy history_r1250_a1200 %*
exit /b %errorlevel%
