@echo off
call "%~dp0_run.cmd" --policy pdf_hybrid_rollout %*
exit /b %errorlevel%
