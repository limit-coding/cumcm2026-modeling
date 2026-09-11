@echo off
call "%~dp0_run.cmd" --policy github_square_rr %*
exit /b %errorlevel%
