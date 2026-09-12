@echo off
setlocal
chcp 65001 >nul
pushd "%~dp0"
where py >nul 2>&1
if errorlevel 1 goto use_python
py -3.12 -c "import sys" >nul 2>&1
if errorlevel 1 goto use_launcher
py -3.12 -B -X utf8 start.py %*
goto finished
:use_launcher
py -3 -B -X utf8 start.py %*
goto finished
:use_python
python -B -X utf8 start.py %*
:finished
set "RESULT=%errorlevel%"
popd
pause
exit /b %RESULT%
