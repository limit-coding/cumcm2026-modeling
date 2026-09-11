@echo off
call "%~dp0_run.cmd" --policy github_step %*
exit /b %errorlevel%
