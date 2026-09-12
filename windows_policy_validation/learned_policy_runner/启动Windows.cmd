@echo off
setlocal
chcp 65001 >nul
pushd "%~dp0"
where py >nul 2>&1
if errorlevel 1 goto use_python
py -3 -B -X utf8 launch.py %*
goto finished
:use_python
python -B -X utf8 launch.py %*
:finished
set "RESULT=%errorlevel%"
popd
pause
exit /b %RESULT%
