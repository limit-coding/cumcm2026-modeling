@echo off
setlocal
chcp 65001 >nul
pushd "%~dp0..\.."
if exist ".venv\Scripts\python.exe" (
  ".venv\Scripts\python.exe" -B -X utf8 run_b3_policy.py --backend official %*
) else (
  py -3 -B -X utf8 run_b3_policy.py --backend official %*
)
set "RESULT=%errorlevel%"
if not "%RESULT%"=="0" echo Run failed. Keep this window and see README.md.
popd
pause
exit /b %RESULT%
