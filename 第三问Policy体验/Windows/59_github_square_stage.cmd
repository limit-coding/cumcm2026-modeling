@echo off
call "%~dp0_run.cmd" --policy github_square_stage %*
exit /b %errorlevel%
