@echo off
chcp 65001 >nul
setlocal
cd /d "%~dp0"
set "b4_python="
if exist "%~dp0.venv\Scripts\python.exe" set "b4_python=%~dp0.venv\Scripts\python.exe"
if not defined b4_python if exist "%~dp0..\.venv\Scripts\python.exe" set "b4_python=%~dp0..\.venv\Scripts\python.exe"
if not defined b4_python if exist "%~dp0..\..\.venv\Scripts\python.exe" set "b4_python=%~dp0..\..\.venv\Scripts\python.exe"
if not defined b4_python (
    echo Python environment missing. See 第三问新版自动官方演练说明.md
    if /i not "%~1"=="--check" pause
    exit /b 1
)
"%b4_python%" -B -X utf8 "%~dp0run_b3_compact_official.py" %*
set "b4_exit_code=%errorlevel%"
if /i "%~1"=="--check" exit /b %b4_exit_code%
echo.
pause
exit /b %b4_exit_code%
