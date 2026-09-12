@echo off
chcp 65001 >nul
setlocal
set "ROOT=%~dp0"
if not exist "%ROOT%run.py" set "ROOT=%~dp0..\"
cd /d "%ROOT%"
if exist "%ROOT%.venv\Scripts\python.exe" (
  "%ROOT%.venv\Scripts\python.exe" -B -X utf8 "%ROOT%run.py" --all --question 3 %*
) else (
  py -3 -B -X utf8 "%ROOT%run.py" --all --question 3 %*
)
set "RESULT=%ERRORLEVEL%"
pause
exit /b %RESULT%
