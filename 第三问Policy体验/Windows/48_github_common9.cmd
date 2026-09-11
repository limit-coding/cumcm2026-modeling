@echo off
call "%~dp0_run.cmd" --policy github_common9 %*
exit /b %errorlevel%
