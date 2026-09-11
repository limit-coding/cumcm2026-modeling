@echo off
call "%~dp0_run.cmd" --policy github_all %*
exit /b %errorlevel%
