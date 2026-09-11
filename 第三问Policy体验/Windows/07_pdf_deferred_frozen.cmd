@echo off
call "%~dp0_run.cmd" --policy pdf_deferred_frozen %*
exit /b %errorlevel%
