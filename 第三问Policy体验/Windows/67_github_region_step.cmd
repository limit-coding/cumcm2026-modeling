@echo off
call "%~dp0_run.cmd" --policy github_region_step %*
exit /b %errorlevel%
