@echo off
call "%~dp0_run.cmd" --policy github_common8 %*
exit /b %errorlevel%
