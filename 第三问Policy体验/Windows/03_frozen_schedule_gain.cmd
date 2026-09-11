@echo off
call "%~dp0_run.cmd" --policy frozen_schedule_gain %*
exit /b %errorlevel%
