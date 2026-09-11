@echo off
call "%~dp0_run.cmd" --policy history_negative_lookahead_100 %*
exit /b %errorlevel%
