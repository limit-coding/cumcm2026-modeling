@echo off
call "%~dp0_run.cmd" --policy github_free8 %*
exit /b %errorlevel%
