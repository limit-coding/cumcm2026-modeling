@echo off
call "%~dp0_run.cmd" --policy github_p1_dynamic %*
exit /b %errorlevel%
