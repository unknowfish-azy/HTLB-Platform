# -*- coding: utf-8 -*-
"""编译 HTLB 后端（PowerShell 调 mvn，绕开 Git Bash 缺 coreutils 的问题）。"""
import subprocess
import sys

ROOT = r"E:\Projects\HTLB-Platform"
MVN = r"D:\RuanJianKaiFa\RuanJianKaiFa Package\apache-maven-3.9.15\bin\mvn.CMD"

# 先只 compile 验证语法，成功后 package 出 jar
cmd = [MVN, "-B", "-q", "-DskipTests", "package"]
print("RUN:", " ".join(cmd))
p = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True,
                   encoding="utf-8", errors="replace")
print("RC:", p.returncode)
out = (p.stdout or "") + (p.stderr or "")
# 只保留有效信息，避免刷屏
keep = []
for line in out.splitlines():
    low = line.lower()
    if ("error" in low or "build failure" in low or "warning: " in low
            or ".java" in line or "BUILD" in line or "jar" in low):
        keep.append(line)
print("\n".join(keep[-120:]))
sys.exit(p.returncode)
