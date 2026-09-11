@echo off
call "%~dp0_run.cmd" --policy github_square_pool %*
exit /b %errorlevel%
