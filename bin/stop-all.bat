@echo off
REM =====================================================================
REM  HTLB-Platform 一键关闭（全部服务）
REM
REM  用法:
REM    bin\stop-all.bat           停 控制台5177 / 旧版界面5176 / 后端8088 / 微服务5099-5104
REM    bin\stop-all.bat /dry      只打印将要停什么，不真杀（先确认再动手）
REM    bin\stop-all.bat /deps     额外停 Ollama(11434) 与 Redis(6379)
REM    bin\stop-all.bat /dry /deps
REM
REM  安全策略（避免误杀别人的进程）：
REM    * 只按「本项目的约定端口」找监听进程，不按进程名全局杀；
REM    * 杀之前对一下进程名，对不上（端口被别的程序占了）就跳过并提示；
REM    * 用 taskkill /T 连子进程一起收，npm -> node 这种父子进程才不会残留；
REM    * MySQL(3306) 默认不动 —— 它是系统服务，要走 net stop 或 services.msc。
REM =====================================================================
setlocal EnableDelayedExpansion

set "DRY="
set "DEPS="

:parse
if "%~1"=="" goto parsed
if /i "%~1"=="/dry"  set "DRY=1"
if /i "%~1"=="/deps" set "DEPS=1"
shift
goto parse

:parsed
echo.
if defined DRY (echo   盘算台 HTLB-Platform 关闭预览（/dry，不会真杀）) else (echo   盘算台 HTLB-Platform 关闭中…)
echo.

REM ---- 先停前端，再停后端，最后停微服务（反向于启动顺序） ----
call :killport 5177 node.exe          "控制台 htlb-console"
call :killport 5176 node.exe          "旧版界面 htlb-ui"
call :killport 8088 java.exe          "后端 htlb-admin"
call :killport 5099 python.exe        "微服务 mini 智能体"
call :killport 5100 python.exe        "微服务 qimen 奇门"
call :killport 5101 python.exe        "微服务 rag 知识库"
call :killport 5102 python.exe        "微服务 wuxing 五行"
call :killport 5103 python.exe        "微服务 stock 行情"
call :killport 5104 python.exe        "微服务 bazi 八字"

if defined DEPS (
  call :killport 11434 ollama         "本地大模型 Ollama"
  call :killport 6379  redis-server   "缓存 Redis"
) else (
  echo   [keep] 11434 Ollama / 6379 Redis / 3306 MySQL 保持运行 ^(加 /deps 才停前两个^)
)

REM ---- 复查：端口真的释放了吗？（避免「脚本说完成、服务其实还活着」） ----
echo.
if defined DRY (
  echo   预览模式：以下端口当前仍被占用（未真杀，属正常）
) else (
  echo   复查端口释放情况…
)
set "LEFTOVER="
for %%P in (5177 5176 8088 5099 5100 5101 5102 5103 5104) do (
  call :portbusy %%P
  if defined BUSY (
    call :whoown %%P
    echo   [残留] %%P 仍在监听 -^> !OWNER!
    set "LEFTOVER=1"
  )
)
if not defined LEFTOVER echo   全部端口已释放。

REM ---- 补杀：不占端口的遗留进程（看护进程 / 端口已死但进程还活的服务） ----
REM 只按端口杀是不够的：start_local_services.py --stay 这类看护进程不监听端口，
REM 杀完端口它照样活着，还会一直握着 tools\logs\*.log 的句柄（打包时会报文件被占用）。
echo   遗留进程清理（按命令行匹配，端口杀不到的那类）：
call :killleftover

if not defined DRY (
  echo.
  if defined LEFTOVER (
    echo   有端口未释放：先看上面 [残留] 行的进程名。
    echo   若是你自己的软件占用（如 Trae CN.exe 占 5100），属正常，不用管。
    echo   若是本项目服务赖着不走，手动杀：taskkill /F /T /PID ^<上面显示的PID^>
  ) else (
    echo   完成。用 bin\status-all.bat 可再确认一次。
  )
)
echo.
if not defined HTLB_NO_PAUSE pause
exit /b 0

REM =====================================================================
REM :killleftover   按命令行补杀「不占端口」的遗留进程
REM
REM 为什么需要：只按端口杀会漏掉两类东西 ——
REM   1) start_local_services.py --stay 看护进程：不监听端口，杀完端口它照活，
REM      还一直握着 tools\logs\*.log 的句柄（打包时会报「文件被其它进程使用」）；
REM   2) 端口已释放但进程还在的僵尸服务。
REM 匹配范围刻意收窄，避免误杀别的 Python 项目：
REM   python.exe 且 (命令行含 start_local_services.py) 或 (含 tools 且含 _server.py)
REM   node.exe   且 (含 vite) 且 (含 htlb-console 或 htlb-ui)
REM 下面 PowerShell 输出刻意用 ASCII，避免 cmd(GBK) 里出现乱码。
REM =====================================================================
:killleftover
REM -ErrorAction SilentlyContinue：进程可能在我们枚举后自己退了，别抛一堆红字
set "PSACT=Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue"
if defined DRY set "PSACT=Write-Host ('     would kill PID=' + $_.ProcessId)"
powershell -NoProfile -Command "$n = @('start_local_services.py','mini_server.py','qimen_server.py','rag_server.py','wuxing_server.py','stock_server.py','bazi_server.py'); $p = @(); $p += Get-CimInstance Win32_Process -Filter \"Name='python.exe'\" | Where-Object { $c = $_.CommandLine; (($c -like '*tools*') -or ($c -like '*HTLB-Platform*')) -and ($n | Where-Object { $c -like ('*' + $_ + '*') }) }; $p += Get-CimInstance Win32_Process -Filter \"Name='node.exe'\" | Where-Object { ($_.CommandLine -like '*vite*') -and (($_.CommandLine -like '*htlb-console*') -or ($_.CommandLine -like '*htlb-ui*')) }; if ($p.Count -eq 0) { Write-Host '     [ok] no leftover process' } else { $p | ForEach-Object { Write-Host ('     [stop] PID=' + $_.ProcessId + '  ' + $_.Name); %PSACT% } }"
exit /b

REM =====================================================================
REM :killport <端口> <期望进程名关键字> <显示名>
REM =====================================================================
:killport
set "PORT=%~1"
set "WANT=%~2"
set "LABEL=%~3"
for /f "tokens=5" %%p in ('netstat -ano ^| findstr ":%PORT% " ^| findstr LISTENING') do (
  call :killpid %%p "%WANT%" "%LABEL%" %PORT%
)
exit /b

REM =====================================================================
REM :killpid <pid> <期望进程名关键字> <显示名> <端口>
REM =====================================================================
:killpid
set "PID=%~1"
set "WANT=%~2"
set "LABEL=%~3"
set "PORT=%~4"
if "%PID%"=="" exit /b
REM 同一个 PID 在 IPv4/IPv6 两行都会出现，去重避免重复 taskkill
if defined KILLED_%PID% exit /b
set "KILLED_%PID%=1"

set "PNAME="
for /f "tokens=1 delims=," %%n in ('tasklist /fi "PID eq %PID%" /fo csv /nh 2^>nul') do set "PNAME=%%~n"
if not defined PNAME exit /b
REM tasklist 查不到时第一行是 INFO 提示，直接跳过
echo %PNAME% | findstr /i "INFO" >nul
if %errorlevel%==0 exit /b

echo %PNAME% | findstr /i "%WANT%" >nul
if %errorlevel%==0 (
  if defined DRY (
    echo   [dry]  %PORT%  %LABEL%  PID=%PID%  进程=%PNAME%
  ) else (
    echo   [stop] %PORT%  %LABEL%  PID=%PID%  进程=%PNAME%
    taskkill /F /T /PID %PID% >nul 2>&1
    REM 给系统一点回收时间（端口是否真释放，由末尾统一复查）
    ping -n 3 127.0.0.1 >nul
  )
) else (
  echo   [skip] %PORT%  %LABEL%  端口上是 %PNAME%（PID=%PID%），不是本项目服务，未做处理
)
exit /b

REM =====================================================================
REM :portbusy <端口>   端口有人在 LISTENING 则置 BUSY=1，否则清空
REM =====================================================================
:portbusy
set "BUSY="
netstat -ano | findstr ":%~1 " | findstr LISTENING >nul
if %errorlevel%==0 set "BUSY=1"
exit /b

REM =====================================================================
REM :whoown <端口>   把监听者的 PID 与进程名放进 OWNER
REM =====================================================================
:whoown
set "OWNER=未知进程"
for /f "tokens=5" %%p in ('netstat -ano ^| findstr ":%~1 " ^| findstr LISTENING') do (
  for /f "tokens=1 delims=," %%n in ('tasklist /fi "PID eq %%p" /fo csv /nh 2^>nul') do (
    set "OWNER=PID=%%p %%~n"
  )
)
exit /b
