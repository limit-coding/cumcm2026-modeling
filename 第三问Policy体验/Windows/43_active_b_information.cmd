@echo off
call "%~dp0_run.cmd" --policy active_b_information %*
exit /b %errorlevel%
