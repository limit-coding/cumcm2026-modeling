@echo off
call "%~dp0_run.cmd" --policy github_p2_dynamic %*
exit /b %errorlevel%
