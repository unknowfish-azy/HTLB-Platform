@echo off
echo.
echo [信息] 使用 Jar 运行 Web 工程 (htlb-admin)
echo.

cd %~dp0
cd ../htlb-admin/target

set JAVA_OPTS=-Xms256m -Xmx768m -XX:MaxMetaspaceSize=256m

REM 显式指定端口, 绕开环境变量对 server.port 的覆盖
java %JAVA_OPTS% -jar htlb-admin.jar --server.port=8088 --logging.level.com.htlb=info

cd ../../bin
pause
