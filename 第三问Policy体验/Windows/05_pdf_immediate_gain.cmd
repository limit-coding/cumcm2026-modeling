@echo off
call "%~dp0_run.cmd" --policy pdf_immediate_gain %*
exit /b %errorlevel%
