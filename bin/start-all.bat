@echo off
REM =====================================================================
REM  HTLB-Platform һ��������ȫ������
REM
REM  �÷�:
REM    bin\start-all.bat          ���� 6 �� Python ΢���� + ��� 8088 + ����̨ 5177
REM    bin\start-all.bat ui       ���������ɰ� Vue ���� htlb-ui(5176)
REM
REM  ����˳�������������ܷ���:
REM    1) Python ΢���� 5099-5104   ��˱�����Ҫת��������
REM    2) ��� htlb-admin 8088     jar ȱʧ����ʾ�ȴ��
REM    3) ����̨ htlb-console 5177 dev server������ /api �� 8088
REM    4) [��ѡ] �ɰ���� 5176
REM
REM  �ݵȣ��˿����ڼ����ķ���������������ظ���ռ�˿ڡ�
REM  ÿ������һ����С�����ڣ���Ҫ����־ȥ�������㿪���ɡ�
REM  �˿�ȫ���� bin\status-all.bat��
REM =====================================================================
setlocal EnableDelayedExpansion

REM ---- ��λ��Ŀ��Ŀ¼ ----
for %%i in ("%~dp0..") do set "ROOT=%%~fi"
cd /d "%ROOT%"

REM ---- load .env (KEY=VALUE; # starts a comment) ----
if exist "%ROOT%\.env" for /f "usebackq eol=# tokens=1,* delims==" %%a in ("%ROOT%\.env") do set "%%a=%%b"

echo.
echo   ����̨ HTLB-Platform �����С�  ��Ŀ����%ROOT%
echo.

REM ---- ����ʱ̽�⣨�Ҳ����ͻ��˵� PATH ���ͬ����� ----
set "PY=C:\Users\33908\.workbuddy\binaries\python\envs\default\Scripts\python.exe"
if not exist "%PY%" set "PY=python"

set "JH=C:\Users\33908\scoop\apps\openjdk21\current"
if not exist "%JH%\bin\java.exe" set "JH=%JAVA_HOME%"
if not exist "%JH%\bin\java.exe" set "JH="

set "NODEDIR=D:\RuanJianKaiFa\RuanJianKaiFa Package\nodejs"
if exist "%NODEDIR%" set "PATH=%NODEDIR%;%PATH%"

REM ---- 0) ����������飨ȱ��ֻ���棬�����������ݿ�/����ͨ����ϵͳ���� ----
call :portbusy 3306
if defined BUSY (echo   [ok]   3306 MySQL �Ѿ���) else (echo   [warn] 3306 MySQL δ���������������ӿڻᱨ����Դ����)
call :portbusy 6379
if defined BUSY (echo   [ok]   6379 Redis �Ѿ���) else (echo   [warn] 6379 Redis δ��������¼̬/���治����)

REM ---- 1) Python ΢���� ----
call :ensurepy 5099 mini_server.py   "htlb-mini-5099"
call :ensurepy 5100 qimen_server.py  "htlb-qimen-5100"
call :ensurepy 5101 rag_server.py    "htlb-rag-5101"
call :ensurepy 5102 wuxing_server.py "htlb-wuxing-5102"
call :ensurepy 5103 stock_server.py  "htlb-stock-5103"
call :ensurepy 5104 bazi_server.py   "htlb-bazi-5104"

REM ---- 2) ��� 8088 ----
REM ������ʽ --server.port����������� SERVER__PORT ֮��ı����ᱻ Spring ���ɰ�
REM ���߶˿ڣ��ȹ��������ȥռ 64160 Ȼ������ʧ�ܣ���
call :portbusy 8088
if defined BUSY (
  echo   [skip] 8088 �����������
) else (
  if not exist "%ROOT%\htlb-admin\target\htlb-admin.jar" (
    echo   [warn] 8088 ��� jar �����ڣ�%ROOT%\htlb-admin\target\htlb-admin.jar
    echo         ���ȴ����mvn -DskipTests package
  ) else (
    if not defined JH (
      echo   [warn] δ�ҵ� JDK��������ˣ������� JAVA_HOME��
    ) else (
      start "htlb-backend-8088" /min "%JH%\bin\java.exe" -Xms64m -Xmx512m -XX:MaxMetaspaceSize=160m -XX:ReservedCodeCacheSize=96m -XX:MaxDirectMemorySize=128m -XX:+UseSerialGC -XX:+ExitOnOutOfMemoryError -jar "%ROOT%\htlb-admin\target\htlb-admin.jar" --server.port=8088 --logging.level.com.htlb=info
      echo   [start] 8088 ��������С�
    )
  )
)

REM ---- 3) ����̨ 5177 ----
call :portbusy 5177
if defined BUSY (
  echo   [skip] 5177 ����̨��������
) else (
  pushd "%ROOT%\htlb-console"
  start "htlb-console-5177" /min cmd /c "npm run dev"
  popd
  echo   [start] 5177 ����̨�����С�
)

REM ---- 4) �ɰ� Vue ���棨��ѡ���� ui ���� ----
set "WANT_UI="
for %%a in (%*) do if /i "%%~a"=="ui" set "WANT_UI=1"
if defined WANT_UI (
  call :portbusy 5176
  if defined BUSY (
    echo   [skip] 5176 �ɰ������������
  ) else (
    pushd "%ROOT%\htlb-ui"
    start "htlb-ui-5176" /min cmd /c "npm run dev"
    popd
    echo   [start] 5176 �ɰ���������С�
  )
)

REM ---- 5) �Ⱥ�˼������������ 90 �룩������һ��Ѳ�� ----
set "WAITED=0"
:wait8088
call :portbusy 8088
if defined BUSY goto started
if !WAITED! GEQ 90 goto started
<nul set /p=.
REM �� ping ���ȴ���timeout /t �� stdin ���ض���ʱ�ᱨ����֧���������¶���
ping -n 3 127.0.0.1 >nul
set /a WAITED+=2
goto wait8088

:started
echo.
echo   ΢���� 5099 ������ / 5100 ���� / 5101 ֪ʶ��RAG / 5102 ���� / 5103 ���� / 5104 ����
echo   ��˽ӿ�   http://localhost:8088
echo   ����̨���� http://localhost:5177/
echo   ����̨���� http://localhost:8088/console/  (������ htlb-console �� npm run build)
echo.
call "%~dp0status-all.bat"
echo.
REM ˫������ʱ�����ڿ�������� restart-all.bat ����ʱ��HTLB_NO_PAUSE=1������ס
if not defined HTLB_NO_PAUSE pause
exit /b 0

REM =====================================================================
REM :portbusy <�˿�>   �˿������� LISTENING ���� BUSY=1���������
REM =====================================================================
:portbusy
set "BUSY="
netstat -ano | findstr ":%~1 " | findstr LISTENING >nul
if %errorlevel%==0 set "BUSY=1"
exit /b

REM =====================================================================
REM :ensurepy <�˿�> <�ű���> <���ڱ���>
REM =====================================================================
:ensurepy
call :portbusy %~1
if defined BUSY (
  REM �˿ڱ�˭ռ��Ҫ˵���ף��������ϴ�û�ظɾ���Ҳ�����Ǳ���������� IDE�����˶˿�
  call :whoown %~1
  echo   [skip] %~1 �˿��ѱ�ռ�� -^> %OWNER%
) else (
  if not exist "%ROOT%\tools\%~2" (
    echo   [warn] %~1 �ű�ȱʧ��tools\%~2
  ) else (
    start "%~3" /min "%PY%" -X utf8 tools\%~2
    echo   [start] %~1 ������ ^(tools\%~2^)
  )
)
exit /b

REM =====================================================================
REM :whoown <�˿�>   �Ѽ����ߵ� PID ��������Ž� OWNER
REM =====================================================================
:whoown
set "OWNER=δ֪����"
for /f "tokens=5" %%p in ('netstat -ano ^| findstr ":%~1 " ^| findstr LISTENING') do (
  for /f "tokens=1 delims=," %%n in ('tasklist /fi "PID eq %%p" /fo csv /nh 2^>nul') do (
    set "OWNER=PID=%%p %%~n"
  )
)
exit /b
