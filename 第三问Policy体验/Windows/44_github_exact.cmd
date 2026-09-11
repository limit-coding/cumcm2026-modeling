@echo off
call "%~dp0_run.cmd" --policy github_exact %*
exit /b %errorlevel%
