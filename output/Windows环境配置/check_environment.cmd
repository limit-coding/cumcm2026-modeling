@echo off
cd /d "%~dp0"
"%~dp0.venv\Scripts\python.exe" "%~dp0check_environment.py"
pause
