@echo off
call "%~dp0_run.cmd" --policy pdf_deferred_rollout %*
exit /b %errorlevel%
