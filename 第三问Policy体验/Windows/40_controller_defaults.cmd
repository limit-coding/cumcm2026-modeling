@echo off
call "%~dp0_run.cmd" --policy controller_defaults %*
exit /b %errorlevel%
