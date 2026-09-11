@echo off
call "%~dp0_run.cmd" --policy github_hybrid %*
exit /b %errorlevel%
