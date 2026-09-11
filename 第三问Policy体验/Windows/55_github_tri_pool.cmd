@echo off
call "%~dp0_run.cmd" --policy github_tri_pool %*
exit /b %errorlevel%
