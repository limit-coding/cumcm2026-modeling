@echo off
call "%~dp0_run.cmd" --policy frozen_schedule_rollout %*
exit /b %errorlevel%
