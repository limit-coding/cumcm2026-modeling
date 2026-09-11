@echo off
call "%~dp0_run.cmd" --policy frozen %*
exit /b %errorlevel%
