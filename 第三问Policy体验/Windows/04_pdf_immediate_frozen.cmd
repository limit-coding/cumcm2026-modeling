@echo off
call "%~dp0_run.cmd" --policy pdf_immediate_frozen %*
exit /b %errorlevel%
