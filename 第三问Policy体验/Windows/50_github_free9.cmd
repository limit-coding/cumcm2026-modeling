@echo off
call "%~dp0_run.cmd" --policy github_free9 %*
exit /b %errorlevel%
