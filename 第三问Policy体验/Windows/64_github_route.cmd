@echo off
call "%~dp0_run.cmd" --policy github_route %*
exit /b %errorlevel%
