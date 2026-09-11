@echo off
call "%~dp0_run.cmd" --policy github_bound_all %*
exit /b %errorlevel%
