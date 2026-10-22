@echo off
REM =====================================================================
REM  HTLB-Platform 全部服务健康巡检
REM
REM  用法: bin\status-all.bat
REM  实际逻辑在 tools\status_all.py（纯标准库），bat 只负责找 python 并调用。
REM =====================================================================
setlocal EnableDelayedExpansion

for %%i in ("%~dp0..") do set "ROOT=%%~fi"
cd /d "%ROOT%"

set "PY=C:\Users\33908\.workbuddy\binaries\python\envs\default\Scripts\python.exe"
if not exist "%PY%" set "PY=python"

"%PY%" -X utf8 tools\status_all.py
if errorlevel 1 (
  echo   python 不可用，退回只看端口：
  echo.
  for %%P in (3306 6379 11434 8088 5177 5176 5099 5100 5101 5102 5103 5104) do (
    netstat -ano | findstr ":%%P " | findstr LISTENING >nul
    if errorlevel 1 (echo   %%P 离线) else (echo   %%P 在线)
  )
)
exit /b 0
