@echo off
REM HTLB-Platform 一键启动:后端 8088 (JDK21) + 前端 5176
set JAVA_HOME=C:\Users\33908\scoop\apps\openjdk21\current
set PATH=%JAVA_HOME%\bin;%PATH%

start "htlb-backend-8088" cmd /k "%JAVA_HOME%\bin\java.exe -jar E:\Projects\HTLB-Platform\htlb-admin\target\htlb-admin.jar"
start "htlb-frontend-5176" cmd /k "cd /d E:\Projects\HTLB-Platform\htlb-ui && npm run dev"

echo 后端: http://localhost:8088  前端: http://localhost:5176
