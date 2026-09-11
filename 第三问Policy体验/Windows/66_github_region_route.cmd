@echo off
call "%~dp0_run.cmd" --policy github_region_route %*
exit /b %errorlevel%
