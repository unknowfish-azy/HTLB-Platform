# -*- coding: utf-8 -*-
"""三合一智能体 —— 开源数据集抓取（REA 模式：仅限公开开源仓库）

目标（全部为公开 GitHub 开源仓库，协议：A=CC BY 4.0 / B=MIT / C=见各仓库 LICENSE）
  A 高性价比人生指南 : eternity4719/HowToLiveBetter   -> 本地已有副本，增量 pull + 复制 book/
  B SBTI 赛博人格    : pingfanfan/SBTI                -> data/*.json + src/engine.js
  C 开源八字命理     : Zijian-Ni/tianji               -> 天机（排盘/用神/流年/神煞）
                      dglijin-oss/chinese-metaphysics-skills -> bazi-pan-skill（纯 Python）
                      zaoxu001/tianzhi-core           -> 面向 AI 的结构化计算核心
"""
import os, subprocess, sys, json, shutil

# ---- 项目根：支持 HTLB_ROOT 覆盖，否则按本文件深度自动上溯 ----
if "HTLB_ROOT" in os.environ:
    ROOT = os.environ["HTLB_ROOT"]
else:
    ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

RAW = os.path.join(ROOT, "datasets", "raw")
LOG = []

def log(s):
    LOG.append(str(s))
    print(str(s))

def run(cmd, cwd=None):
    p = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True,
                       encoding="utf-8", errors="replace", shell=True)
    log("  $ " + cmd)
    if p.stdout.strip():
        log("  | " + p.stdout.strip().replace("\n", "\n  | ")[:1500])
    if p.stderr.strip():
        log("  ! " + p.stderr.strip().replace("\n", "\n  ! ")[:1500])
    return p.returncode

def ensure(d):
    os.makedirs(d, exist_ok=True)

def clone(name, url, dest):
    if os.path.isdir(os.path.join(dest, ".git")):
        log("[SKIP] %s 已存在，执行 pull" % name)
        run("git pull --ff-only --depth 1", cwd=dest)
        return True
    ensure(os.path.dirname(dest))
    if os.path.isdir(dest):
        shutil.rmtree(dest, ignore_errors=True)
    rc = run('git clone --depth 1 "%s" "%s"' % (url, dest))
    if rc != 0:
        log("  [FAIL] %s 克隆失败 rc=%d" % (name, rc))
        return False
    log("  [OK] %s" % name)
    return True

ensure(RAW)
log("=" * 70)
log("目标根目录: %s" % RAW)
log("=" * 70)

# ---------- A: 人生指南（本地已有仓库，增量同步） ----------
log("\n[A] 高性价比人生指南 eternity4719/HowToLiveBetter")
src_a = r"E:\Projects\HowToLiveBetter"
dest_a = os.path.join(RAW, "HowToLiveBetter")
if os.path.isdir(os.path.join(src_a, ".git")):
    run("git pull --ff-only", cwd=src_a)
    run("git rev-parse HEAD", cwd=src_a)
    ensure(dest_a)
    bk_src, bk_dst = os.path.join(src_a, "book"), os.path.join(dest_a, "book")
    ensure(bk_dst)
    n = 0
    for f in sorted(os.listdir(bk_src)):
        if f.endswith(".md"):
            shutil.copy2(os.path.join(bk_src, f), os.path.join(bk_dst, f))
            n += 1
    for f in ("LICENSE", "README.md"):
        p = os.path.join(src_a, f)
        if os.path.exists(p):
            shutil.copy2(p, os.path.join(dest_a, f))
    log("  [OK] 复制 book/*.md 共 %d 个文件" % n)
else:
    log("  [WARN] 本地副本不存在，尝试远程克隆")
    clone("HowToLiveBetter", "https://github.com/eternity4719/HowToLiveBetter.git", dest_a)

# ---------- B: SBTI ----------
log("\n[B] SBTI 赛博人格测试")
ok_b = clone("SBTI(primary)", "https://github.com/pingfanfan/SBTI.git",
             os.path.join(RAW, "SBTI"))
if not ok_b:
    log("  [FALLBACK] 尝试镜像 Marukon/SBTI")
    clone("SBTI(mirror)", "https://github.com/Marukon/SBTI.git",
          os.path.join(RAW, "SBTI"))
if not os.path.isdir(os.path.join(RAW, "SBTI", ".git")):
    log("  [FALLBACK2] 尝试 52IIS/52IIS_Tools (public/SBTI)")
    clone("52IIS_Tools", "https://github.com/52IIS/52IIS_Tools.git",
          os.path.join(RAW, "52IIS_Tools"))

# ---------- C: 八字 ----------
log("\n[C] 开源八字命理")
clone("tianji", "https://github.com/Zijian-Ni/tianji.git",
      os.path.join(RAW, "tianji"))
clone("chinese-metaphysics-skills", "https://github.com/dglijin-oss/chinese-metaphysics-skills.git",
      os.path.join(RAW, "chinese-metaphysics-skills"))
clone("tianzhi-core", "https://github.com/zaoxu001/tianzhi-core.git",
      os.path.join(RAW, "tianzhi-core"))

# ---------- 汇总 ----------
log("\n" + "=" * 70)
log("抓取结果汇总")
log("=" * 70)
for name in sorted(os.listdir(RAW)):
    d = os.path.join(RAW, name)
    if not os.path.isdir(d):
        continue
    cnt = 0
    size = 0
    for root, dirs, files in os.walk(d):
        dirs[:] = [x for x in dirs if x != ".git"]
        for f in files:
            cnt += 1
            try:
                size += os.path.getsize(os.path.join(root, f))
            except Exception:
                pass
    log("  %-32s files=%-5d size=%8.2f KB" % (name, cnt, size / 1024.0))

with open(os.path.join(ROOT, "tools", "_fetch_repos.log"), "w", encoding="utf-8") as f:
    f.write("\n".join(LOG))
print("\n[LOGGED]")
