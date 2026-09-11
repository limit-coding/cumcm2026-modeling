@echo off
call "%~dp0_run.cmd" --policy github_bound_original %*
exit /b %errorlevel%
