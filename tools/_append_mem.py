# -*- coding: utf-8 -*-
"""修正被 shell 反引号展开污染的工作日志尾部，并重新追加干净的双栈收敛记录。"""
import io

P = 'E:/Projects/HTLB-Platform/.workbuddy/memory/2026-10-21.md'
MARK = '## 追加：双栈收敛'

s = io.open(P, encoding='utf-8').read()
i = s.find(MARK)
if i >= 0:
    s = s[:i].rstrip() + '\n'
    print('truncated at', i)
else:
    print('marker not found, append only')

add = """

---

## 追加：双栈收敛 —— React 控制台由后端 8088 单端口托管在 /console/ 下

上一轮收尾时列了「Vue 5176 / React 5177 双栈需择一」，用户选了收敛。已落地。

### 关键取舍：挂 /console 前缀而不是根路径
根路径在 RuoYi 里被 Shiro 过滤链最后那条 user 规则罩着，且 /login 已被 Thymeleaf
登录页占住（SysLoginController 返回视图 login）。若把 SPA 挂到根，未登录访问会被
302 到老登录页。所以挂 /console 前缀：一条 Shiro anon 规则就能覆盖全部前端路由，
且与 /css、/js、/htlb 等既有静态路径零冲突。

### 改动清单
- htlb-console/vite.config.ts：改成函数式配置，base 按 command 切换
  （dev 用根路径，build 用 /console/）
- htlb-console/src/main.tsx：BrowserRouter basename 取 import.meta.env.BASE_URL，
  dev/build 自动对齐，不要手改路由字符串
- 新增 htlb-admin 下 controller/console/ConsoleViewController.java：
  从 htlb.console.dist 外部目录读文件，未命中回落 index.html 做 SPA fallback；
  normalize + startsWith 防目录穿越；index.html 走 no-cache、assets 缓存 7 天；
  按扩展名判 MIME
- ShiroConfig：新增 /console 与 /console 通配路径 -> anon
- application.yml：htlb.console.dist 默认指向 htlb-console/dist，可用环境变量覆盖
- start.bat：后端显式带 --server.port=8088（修上一轮发现的 64160 端口劫持），
  前端从 Vue 5176 换成 React 5177；bin/run.bat 顺手修了写死的 ruoyi-admin.jar
- README.md：启动章节重写，写明单端口与开发两条路径
- 新增 tools/_console_single_port_smoke.mjs

### 验证（实跑）
HTTP：/console/、/console（无斜杠）、/console/rag、/console/calendar、
深链 /console/deep/nested/route 均 200 text/html；assets js/css 200 且 MIME 正确；
目录穿越探测返回 400；老 /login 仍 200 未受影响。
浏览器（Edge 无头，直接打 8088，不起 vite、不 mock 接口）11/11 PASS：
应用挂载、侧栏渲染、八字页自动起算（同源接口真链路）、日历页渲染、
侧栏点击后 URL 仍带 /console 前缀、无 JS 错误、assets 无 4xx。
截图 tools/_shot_console_single_port.png

### 踩坑
- 改 vite.config.ts 成函数式后漏了外层右括号 -> TS1005，改配置也要 typecheck
- mvn package 前必须先停后端（Windows 锁 jar，覆盖会失败），
  PID 用 netstat 找，别误杀 45568（IDE JDT）
- 写 bat 时 Write 工具落 UTF-8，而仓库原有 bat 是 GBK，写完要用 Python 转 GBK，
  否则中文提示乱码
- 用 bash -c 传含反引号的中文长文本会被命令替换展开成垃圾，
  长文本一律写进 .py 文件再执行

### 现状
单端口 http://localhost:8088/console/ 可用（只跑后端一个进程）；
开发仍可 npm run dev 走 5177；Vue htlb-ui 代码保留未删，但不再是默认入口。
"""

io.open(P, 'w', encoding='utf-8').write(s + add)
print('done, size', len(s + add))
