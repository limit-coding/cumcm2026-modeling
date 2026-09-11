@echo off
call "%~dp0_run.cmd" --policy github_square_adaptive %*
exit /b %errorlevel%
