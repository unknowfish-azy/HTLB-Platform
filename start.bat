@echo off
REM 盘算台（HTLB-Platform）一键启动
REM   后端 8088 (JDK21) + React 控制台 htlb-console 5177 + 六个本地 Python 微服务
REM
REM 为什么这里要拉起 Python 服务：左侧菜单的「知识检索 / 确定性测算 / 股票分析 / 智能体」
REM 几组页面的数据都来自这些回环服务（只监听 127.0.0.1）。缺哪个，哪个页面就显示
REM 「服务离线」，点进去是空的——不是页面的 bug，是数据源没起。
set JAVA_HOME=C:\Users\33908\scoop\apps\openjdk21\current
set PATH=%JAVA_HOME%\bin;%PATH%

REM ---- 本地 Python 微服务：端口已在监听就跳过，避免重复启动抢端口 ----
call :ensure 5099 tools\mini_server.py   "htlb-mini-5099"
call :ensure 5100 tools\qimen_server.py  "htlb-qimen-5100"
call :ensure 5101 tools\rag_server.py    "htlb-rag-5101"
call :ensure 5102 tools\wuxing_server.py "htlb-wuxing-5102"
call :ensure 5103 tools\stock_server.py  "htlb-stock-5103"
call :ensure 5104 tools\bazi_server.py   "htlb-bazi-5104"

REM ---- 后端 ----
REM 注意: 必须显式带上 --server.port=8088
REM 否则环境变量会把端口劫持到 64160, 该端口已被其它进程占用, 后端起不来
netstat -ano | findstr ":8088 " >nul
if %errorlevel%==0 (
  echo   8088 后端已在运行, 跳过
) else (
  start "htlb-backend-8088" cmd /k "%JAVA_HOME%\bin\java.exe -jar E:\Projects\HTLB-Platform\htlb-admin\target\htlb-admin.jar --server.port=8088"
)

REM ---- React 控制台 ----
netstat -ano | findstr ":5177 " >nul
if %errorlevel%==0 (
  echo   5177 控制台已在运行, 跳过
) else (
  start "htlb-console-5177" cmd /k "cd /d E:\Projects\HTLB-Platform\htlb-console && npm run dev"
)

echo.
echo   后端接口   http://localhost:8088
echo   控制台开发 http://localhost:5177/
echo   控制台单口 http://localhost:8088/console/
echo              (需先在 htlb-console 下执行 npm run build)
echo.
echo   本地微服务 5099 智能体 / 5100 奇门 / 5101 知识库RAG / 5102 五行 / 5103 行情 / 5104 八字
echo   首次使用请先 mvn -DskipTests package 打过 jar; 没装 python 的话上述微服务会起不来
echo.
echo   旧 Vue 界面 htlb-ui 已不再是默认入口, 代码保留
echo   需要时手动: cd htlb-ui 后 npm run dev, 端口 5176
echo.
pause
exit /b

REM ============================================================
REM :ensure <端口> <脚本相对路径> <窗口标题>
REM 端口已在监听 -> 跳过; 否则新开窗口跑对应的 Python 服务
REM ============================================================
:ensure
netstat -ano | findstr ":%~1 " >nul
if %errorlevel%==0 (
  echo   %~1 已在运行, 跳过
) else (
  start "%~3" cmd /k "cd /d E:\Projects\HTLB-Platform && python -X utf8 %~2"
  echo   %~1 启动中 ^(%~2^)
)
exit /b
