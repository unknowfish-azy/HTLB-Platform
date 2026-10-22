@echo off
REM =====================================================================
REM  盘算台（HTLB-Platform）一键关闭 —— 薄壳
REM
REM  真正的逻辑在 bin\stop-all.bat，这里只是入口。
REM
REM    stop.bat            停 5177 控制台 / 5176 旧版界面 / 8088 后端 / 5099-5104 微服务
REM    stop.bat /dry       只预览将要停什么，不真杀
REM    stop.bat /deps      额外停 Ollama(11434) 与 Redis(6379)
REM
REM  MySQL(3306) 是系统服务，脚本默认不动它。
REM  重启用 bin\restart-all.bat，巡检用 bin\status-all.bat。
REM =====================================================================
call "%~dp0bin\stop-all.bat" %*
