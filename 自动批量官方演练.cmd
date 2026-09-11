@echo off
chcp 65001 >nul
setlocal
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
  echo 缺少项目 Python 环境，请查看 Windows一键运行说明.md。
  pause
  exit /b 1
)
echo 请先打开并登录官方模拟器，停在“演练测试”选择页。
echo.
echo 1. 第三问：01主策略和41新版B，各3局（默认）
echo 2. 第三问：全部43种策略，各1局
echo 3. 第四问：已有锁定策略，连续3局
echo.
set "batch_choice="
set /p "batch_choice=请选择 [回车选1]："
if "%batch_choice%"=="" set "batch_choice=1"
if "%batch_choice%"=="1" goto ab
if "%batch_choice%"=="2" goto all
if "%batch_choice%"=="3" goto fourth
echo 选项无效。
pause
exit /b 1
:ab
".venv\Scripts\python.exe" -B -X utf8 run_official_batch.py --rounds 3
goto done
:all
".venv\Scripts\python.exe" -B -X utf8 run_official_batch.py --policies all --rounds 1
goto done
:fourth
".venv\Scripts\python.exe" -B -X utf8 run_official_batch.py --problem 4 --rounds 3
:done
set "batch_exit=%errorlevel%"
echo.
echo 结果在 official_batch\results\ 对应时间文件夹内，打开 汇总.md。
pause
exit /b %batch_exit%
