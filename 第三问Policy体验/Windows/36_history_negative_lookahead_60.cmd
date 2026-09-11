@echo off
call "%~dp0_run.cmd" --policy history_negative_lookahead_60 %*
exit /b %errorlevel%
