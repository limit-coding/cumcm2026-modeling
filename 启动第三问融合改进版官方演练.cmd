@echo off
chcp 65001 >nul
cd /d "%~dp0"
set "B3_COMPACT_PYTHON=python"
set "B3_COMPACT_PY_ARGS="
if exist "%~dp0.venv\Scripts\python.exe" (
  set "B3_COMPACT_PYTHON=%~dp0.venv\Scripts\python.exe"
) else (
  where py >nul 2>nul
  if not errorlevel 1 (
    set "B3_COMPACT_PYTHON=py"
    set "B3_COMPACT_PY_ARGS=-3"
  )
)
echo 第三问融合改进版 compact_near - 官方演练
echo 请先打开官方模拟器的「问题3演练测试」，等待倒计时结束。
echo.
"%B3_COMPACT_PYTHON%" %B3_COMPACT_PY_ARGS% -B -X utf8 "%~dp0b3_fusion_compact.py" --backend official %*
set "B3_COMPACT_RESULT=%errorlevel%"
if not "%B3_COMPACT_RESULT%"=="0" (
  echo.
  echo 若提示缺少依赖，请在命令行执行：
  echo "%B3_COMPACT_PYTHON%" %B3_COMPACT_PY_ARGS% -m pip install numpy scipy shapely
)
echo.
pause
exit /b %B3_COMPACT_RESULT%
