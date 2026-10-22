@echo off
echo.
echo [信息] 使用 Jar 运行 Web 工程 (htlb-admin)
echo.

cd %~dp0
cd ../htlb-admin/target

set JAVA_OPTS=-Xms64m -Xmx512m -XX:MaxMetaspaceSize=160m -XX:ReservedCodeCacheSize=96m -XX:MaxDirectMemorySize=128m -XX:+UseSerialGC -XX:+ExitOnOutOfMemoryError

REM 显式指定端口, 绕开环境变量对 server.port 的覆盖
java %JAVA_OPTS% -jar htlb-admin.jar --server.port=8088 --logging.level.com.htlb=info

cd ../../bin
pause
