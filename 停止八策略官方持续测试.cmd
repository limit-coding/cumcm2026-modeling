@echo off
chcp 65001 >nul
cd /d "%~dp0"
type nul > "output\官方八策略持续测试\STOP"
echo 已请求在本局结束后停止，已有成绩会保留。
