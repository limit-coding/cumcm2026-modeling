@echo off
call "%~dp0_run.cmd" --policy github_p1_fixed %*
exit /b %errorlevel%
