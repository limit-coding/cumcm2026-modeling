@echo off
call "%~dp0_run.cmd" --policy github_tri_adaptive %*
exit /b %errorlevel%
