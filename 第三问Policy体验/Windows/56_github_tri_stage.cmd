@echo off
call "%~dp0_run.cmd" --policy github_tri_stage %*
exit /b %errorlevel%
