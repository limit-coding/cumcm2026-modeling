@echo off
call "%~dp0_run.cmd" --policy github_guarded_all %*
exit /b %errorlevel%
