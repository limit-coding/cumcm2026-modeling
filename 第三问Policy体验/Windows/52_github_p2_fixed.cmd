@echo off
call "%~dp0_run.cmd" --policy github_p2_fixed %*
exit /b %errorlevel%
