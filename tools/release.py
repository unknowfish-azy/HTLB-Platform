# -*- coding: utf-8 -*-
"""一键发布新版本：打包 → 更新 README 下载入口 → 提交推送 → 打 tag → 创建 GitHub Release → 上传资产。

用法（在仓库根目录执行）：
    python tools/release.py                      # 自动 patch 自增（v1.0.0 → v1.0.1）
    python tools/release.py --bump minor         # minor 自增
    python tools/release.py --version v1.2.0     # 指定版本
    python tools/release.py --dry-run            # 只做打包与演练，不写 README、不碰 git、不发 Release

可选：
    --allow-dirty   工作区有未提交改动时也继续（默认拒绝，避免把无关改动带进发布提交）
    --skip-build    复用 dist-release 里已有的同名 zip，不重新打包
    --skip-git      只打包 + 改 README，不 commit / 不 push / 不打 tag
    --skip-release  做到 push tag 为止，不创建 Release、不传资产

凭据：取自 `git credential fill`（GitHub 已有的凭据管理器），不落盘、不打印。
"""
import argparse
import datetime
import json
import os
import re
import ssl
import subprocess
import sys
import urllib.error
import urllib.request

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = r"E:/Projects/HTLB-Platform"
REPO = "unknowfish-azy/HTLB-Platform"
API = "https://api.github.com/repos/" + REPO
UPLOAD_BASE = "https://uploads.github.com/repos/" + REPO
README = os.path.join(ROOT, "README.md")
CTX = ssl.create_default_context()

# 本机 git 会触发 geometric repack 而超时，统一关掉自动 gc。
# 另外 git config 里的 http.proxy 可能指向已失效的旧代理（本机曾是 127.0.0.1:7890），
# 这里以环境变量里的当前代理为准覆盖，否则 push/ls-remote 会 SSL 握手失败。
GIT = ["git", "-c", "gc.auto=0", "-c", "maintenance.auto=false"]
_PROXY = (os.environ.get("HTTPS_PROXY") or os.environ.get("https_proxy")
          or os.environ.get("HTTP_PROXY") or os.environ.get("http_proxy"))
if _PROXY:
    GIT += ["-c", "http.proxy=" + _PROXY, "-c", "https.proxy=" + _PROXY]

# README 顶部下载入口（整行替换）
DL_RE = re.compile(
    r"^> \*\*下载可运行包\*\*：\[[^\]]*\]\([^)]*\)"
    r"( · \[全部 Releases\]\([^)]*\))?\s*$",
    re.MULTILINE,
)


# ---------------------------------------------------------------- git 基础
def git(args, check=True, input_text=None):
    p = subprocess.run(
        GIT + args, cwd=ROOT, capture_output=True, text=True, input=input_text
    )
    if check and p.returncode != 0:
        raise RuntimeError("git %s 失败：\n%s\n%s" % (" ".join(args), p.stdout, p.stderr))
    return p.stdout.strip()


def git_ok(args):
    return subprocess.run(GIT + args, cwd=ROOT, capture_output=True).returncode == 0


def current_versions():
    """返回 (最新 tag 版本, README 下载行版本)，缺则为 None。"""
    tag = None
    out = git(["describe", "--tags", "--abbrev=0"], check=False)
    if out.startswith("v") and re.match(r"^v\d+\.\d+\.\d+$", out):
        tag = out
    m = re.search(r"releases/download/(v\d+\.\d+\.\d+)/", read_readme())
    return tag, (m.group(1) if m else None)


def read_readme():
    with open(README, encoding="utf-8") as f:
        return f.read()


def parse_ver(v):
    m = re.match(r"^v?(\d+)\.(\d+)\.(\d+)$", v or "")
    if not m:
        raise SystemExit("版本号格式应为 vX.Y.Z，收到：%r" % v)
    return tuple(int(x) for x in m.groups())


def bump_ver(v, kind):
    a, b, c = parse_ver(v)
    if kind == "patch":
        return "v%d.%d.%d" % (a, b, c + 1)
    if kind == "minor":
        return "v%d.%d.0" % (a, b + 1, 0)
    if kind == "major":
        return "v%d.0.0" % (a + 1, 0, 0)
    raise SystemExit("未知 bump 类型：" + kind)


# ---------------------------------------------------------------- 打包
def do_build(version, skip_build):
    zip_path = os.path.join(ROOT, "dist-release", "htlb-platform-%s-win.zip" % version)
    if skip_build and os.path.exists(zip_path):
        print("SKIP_BUILD 复用：" + zip_path)
        return zip_path
    # 延迟导入：tools 目录不在 sys.path 上
    sys.path.insert(0, os.path.join(ROOT, "tools"))
    import _build_release_asset as bra

    date = datetime.date.today().isoformat()
    zip_path, n = bra.build(version, date)
    problems = bra.verify(zip_path)
    if problems:
        raise SystemExit("打包校验失败：\n  - " + "\n  - ".join(problems))
    print("BUILD_OK %s  files=%d  size=%.1f MB" % (zip_path, n, os.path.getsize(zip_path) / 1048576))
    return zip_path


# ---------------------------------------------------------------- README
def readme_line(version, size_mb):
    name = "htlb-platform-%s-win.zip" % version
    return (
        "> **下载可运行包**：[%s · %s（%.1f MB）]"
        "(https://github.com/%s/releases/download/%s/%s)"
        " · [全部 Releases](https://github.com/%s/releases)"
        % (version, name, size_mb, REPO, version, name, REPO)
    )


def apply_readme(version, size_mb, dry_run=False):
    text = read_readme()
    line = readme_line(version, size_mb)
    new_text, n = DL_RE.subn(line, text)
    if n == 0:
        raise SystemExit("README 里找不到「下载可运行包」那一行，请手工确认格式后重试")
    if dry_run:
        print("README 演练（不写盘），将替换为：\n  " + line)
        return False
    with open(README, "w", encoding="utf-8") as f:
        f.write(new_text)
    print("README 已更新：" + line)
    return True


# ---------------------------------------------------------------- GitHub
def token():
    p = subprocess.run(
        ["git", "credential", "fill"],
        input="protocol=https\nhost=github.com\n\n",
        capture_output=True,
        text=True,
    )
    for line in p.stdout.splitlines():
        if line.startswith("password="):
            return line.split("=", 1)[1]
    raise RuntimeError("取不到 GitHub 凭据：请先在 git 里登录/缓存 github.com 凭据")


def gh_req(url, method="GET", data=None, headers=None, timeout=120):
    h = {
        "Authorization": "Bearer " + TOK,
        "Accept": "application/vnd.github+json",
        "User-Agent": "htlb-release-tool",
        "X-GitHub-Api-Version": "2022-11-28",
    }
    if headers:
        h.update(headers)
    body = None
    if data is not None:
        body = data if isinstance(data, bytes) else json.dumps(data).encode("utf-8")
    req = urllib.request.Request(url, data=body, headers=h, method=method)
    return urllib.request.urlopen(req, timeout=timeout, context=CTX)


def release_body(version, asset_name, size_mb):
    return """## HTLB-Platform %(v)s · 可运行发行版

把《高性价比人生指南》知识库做成可检索、可决策辅助的平台。本 Release 提供**开箱即用的 Windows 可运行包**，解压并按 `START-HERE.md` 配置 MySQL 后即可启动，无需重新编译。

### 下载

- **`%(asset)s`**（%(size).1f MB）— 完整可运行包
- 也可以直接下载源码：页面底部 `Source code (zip)` / `Source code (tar.gz)`

### 这个包里有什么

- 后端 `htlb-admin.jar`（Spring Boot 4.1 / Java 21 薄代理）
- 前端构建产物：`dist`（完整控制台）+ `dist-divination`（排盘三件套精简入口）
- 六个本地 Python 微服务：mini 5099 / qimen 5100 / rag 5101 / wuxing 5102 / stock 5103 / bazi 5104
- `datasets/rag/htlb_rag.sqlite`（A–L 十二模块知识库索引）+ 归一化数据 + 八字引擎
- MySQL 建表 / P0 迁移 / 765 条知识正文导入 SQL
- 启动 / 停止 / 巡检脚本、Linux 部署方案、`.env.example`

### 三步启动

1. MySQL 8 建库并导入 `sql/*.sql` 与 `htlb_import.sql`
2. 复制 `.env.example` 为 `.env`，填好 `HTLB_DB_PASSWORD` 与 JDK21 路径
3. 双击 `start.bat` → 打开 <http://localhost:8088/console/>

完整说明见包内 `START-HERE.md`，仓库 README 有架构图与前端技术核心说明。

### 技术栈

React 19 · Vite 8 · TypeScript 7 · Tailwind 4 · Spring Boot 4.1 / Java 21 · MySQL 8 · SQLite FTS5 · Python 微服务 · 本地 Ollama（可选）

### 许可与免责

内容 CC BY 4.0（上游 HowToLiveBetter），代码 MIT。本项目为检索与决策辅助工具，不构成医疗、法律或投资建议。
""" % {"v": version, "asset": asset_name, "size": size_mb}


def publish_release(version, zip_path):
    """创建/复用 Release 并上传资产，返回下载 URL。"""
    asset_name = os.path.basename(zip_path)
    try:
        rel = json.load(gh_req(API + "/releases/tags/" + version))
        print("RELEASE_EXISTS " + rel["html_url"])
    except urllib.error.HTTPError as e:
        if e.code != 404:
            raise
        payload = {
            "tag_name": version,
            "name": "HTLB-Platform %s · 可运行发行版" % version,
            "body": release_body(version, asset_name, os.path.getsize(zip_path) / 1048576),
            "draft": False,
            "prerelease": False,
            "generate_release_notes": False,
        }
        rel = json.load(gh_req(API + "/releases", method="POST", data=payload))
        print("RELEASE_CREATED " + rel["html_url"])

    rid = rel["id"]
    assets = json.load(gh_req(API + "/releases/%d/assets" % rid))
    hit = next((a for a in assets if a["name"] == asset_name), None)
    if hit:
        print("ASSET_EXISTS " + hit["browser_download_url"])
        return hit["browser_download_url"]

    size = os.path.getsize(zip_path)
    print("UPLOADING %s  %.1f MB" % (asset_name, size / 1048576))
    with open(zip_path, "rb") as f:
        blob = f.read()
    url = UPLOAD_BASE + "/releases/%d/assets?name=%s" % (rid, asset_name)
    with gh_req(url, method="POST", data=blob,
                headers={"Content-Type": "application/zip"}, timeout=600) as r:
        asset = json.load(r)
    print("ASSET_UPLOADED size=%d" % asset["size"])
    return asset["browser_download_url"]


# ---------------------------------------------------------------- 流程
def main():
    ap = argparse.ArgumentParser(description="HTLB-Platform 一键发布新版本")
    ap.add_argument("--version", help="指定版本，如 v1.2.0")
    ap.add_argument("--bump", choices=["patch", "minor", "major"], default="patch")
    ap.add_argument("--dry-run", action="store_true", help="演练：打包但不写 README、不碰 git、不发 Release")
    ap.add_argument("--allow-dirty", action="store_true")
    ap.add_argument("--skip-build", action="store_true")
    ap.add_argument("--skip-git", action="store_true")
    ap.add_argument("--skip-release", action="store_true")
    args = ap.parse_args()

    if args.dry_run:
        print("== DRY RUN：以下均为演练，不产生任何远端变更 ==")

    # 1. 版本号
    tag_v, readme_v = current_versions()
    base = readme_v or tag_v or "v1.0.0"
    if args.version:
        version = args.version if args.version.startswith("v") else "v" + args.version
        parse_ver(version)
        print("VERSION 指定为 %s（当前 tag=%s / README=%s）" % (version, tag_v, readme_v))
    else:
        version = bump_ver(base, args.bump)
        print("VERSION %s → %s（当前 tag=%s / README=%s）" % (args.bump, version, tag_v, readme_v))
    if parse_ver(version) <= parse_ver(base):
        raise SystemExit("新版本 %s 未高于当前 %s，请用 --version 指定更高版本" % (version, base))

    if git_ok(["rev-parse", "--verify", "refs/tags/" + version]):
        raise SystemExit("本地已存在 tag %s，请换版本号" % version)
    remote = git(["ls-remote", "--tags", "origin", "refs/tags/" + version], check=False)
    if remote:
        raise SystemExit("远端已存在 tag %s，请换版本号" % version)

    # 2. 前置检查
    for need in ("htlb-admin/target/htlb-admin.jar",
                 "htlb-console/dist/index.html",
                 "htlb-console/dist-divination/index.html"):
        if not os.path.exists(os.path.join(ROOT, need)):
            raise SystemExit("缺少构建产物：%s\n先跑 mvn package 与 npm run build" % need)
    dirty = git(["status", "--porcelain", "--untracked-files=no"], check=False)
    if dirty and not args.allow_dirty:
        raise SystemExit("工作区有未提交改动，拒绝发布：\n" + dirty + "\n确认无误后加 --allow-dirty")

    # 3. 打包
    zip_path = do_build(version, args.skip_build)
    size_mb = os.path.getsize(zip_path) / 1048576

    # 4. README
    apply_readme(version, size_mb, dry_run=args.dry_run)

    if args.skip_git or args.dry_run:
        print("STOP after build（--skip-git / --dry-run）")
        print("DRY_RUN 结果：version=%s  zip=%s  size=%.1f MB" % (version, zip_path, size_mb))
        return

    # 5. 提交 + 推送
    git(["add", "README.md"])
    git(["commit", "-m", "release: %s 可运行发行版（更新 README 下载入口）" % version])
    print("COMMITTED " + git(["rev-parse", "--short", "HEAD"]))
    git(["push", "origin", "main"])
    print("PUSHED main")

    # 6. tag
    git(["tag", "-a", version, "-m", "HTLB-Platform %s" % version])
    git(["push", "origin", version])
    print("TAG_PUSHED " + version)

    if args.skip_release:
        print("STOP after tag（--skip-release）")
        return

    # 7. Release + 资产
    url = publish_release(version, zip_path)
    print("DONE " + url)


TOK = None


if __name__ == "__main__":
    TOK = token()
    main()
