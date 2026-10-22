@echo off
REM =====================================================================
REM  盘算台（HTLB-Platform）一键启动 —— 薄壳
REM
REM  真正的逻辑在 bin\start-all.bat，这里只是入口，避免两份启动逻辑漂移。
REM
REM  会拉起：
REM    后端 htlb-admin 8088 (JDK21)
REM    控制台 htlb-console 5177 (React + Vite)
REM    六个本地 Python 微服务 5099-5104（智能体/奇门/知识库RAG/五行/行情/八字）
REM
REM  为什么必须拉起 Python 服务：左侧菜单「知识检索 / 确定性测算 / 股票分析 /
REM  智能体」几组页面的数据都来自这些回环服务（只监听 127.0.0.1）。缺哪个，
REM  哪个页面就显示「服务离线」——不是页面 bug，是数据源没起。
REM
REM  传 ui 参数还会额外拉起旧版 Vue 界面 htlb-ui(5176)。
REM  关停在 stop.bat，健康巡检在 bin\status-all.bat。
REM =====================================================================
call "%~dp0bin\start-all.bat" %*
