@echo off
call "%~dp0_run.cmd" --policy github_center_exact %*
exit /b %errorlevel%
