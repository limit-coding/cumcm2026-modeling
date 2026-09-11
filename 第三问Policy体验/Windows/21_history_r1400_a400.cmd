@echo off
call "%~dp0_run.cmd" --policy history_r1400_a400 %*
exit /b %errorlevel%
