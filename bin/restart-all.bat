@echo off
REM =====================================================================
REM  HTLB-Platform 全部服务重启
REM
REM  用法: bin\restart-all.bat [ui]      参数原样透传给 start-all.bat
REM  流程: stop-all -> 等端口释放(最多 20 秒) -> start-all
REM =====================================================================
setlocal EnableDelayedExpansion

REM 子脚本看到这个变量就不 pause，避免重启流程卡在按键上
set "HTLB_NO_PAUSE=1"

echo.
echo   步骤 1/2 关闭…
call "%~dp0stop-all.bat"

set "WAITED=0"
:waitfree
netstat -ano | findstr ":8088 " | findstr LISTENING >nul
if errorlevel 1 goto freed
if !WAITED! GEQ 20 goto freed
<nul set /p=.
ping -n 3 127.0.0.1 >nul
set /a WAITED+=2
goto waitfree

:freed
echo.
echo   步骤 2/2 启动…
set "HTLB_NO_PAUSE=1"
call "%~dp0start-all.bat" %*
exit /b 0
