@echo off
call "%~dp0_run.cmd" --policy github_route_step %*
exit /b %errorlevel%
