# -*- coding: utf-8 -*-
"""
D 模块：五行卦象（倪海厦《天纪》体系）归一化
=============================================

数据源
------
`datasets/raw/nihaixia/modules/09_zhenjiu_bencao.md` 的「天纪体系」段：
  * 天纪·天机道 —— 紫微斗数十四主星（含五行属性）+ 十二宫位
  * 天纪·人间道 —— **易经六十四卦人事应用完整表**（64 卦 × 4 列）
  * 天纪·地脉道 —— 六十四卦与阳宅、地理五要
  * 泰卦精解、倪海厦论易经、阴阳五行基础

上游协议
--------
README 与 README_EN 均声明 **MulanPSL-2.0**，但**仓库内未见 LICENSE 文件**
（GitHub API 的 license 字段为 None）。本模块据此记录为「声明 MulanPSL-2.0，
文件缺失，商用前需自行核实」。

产出
----
`datasets/normalized/D_wuxing_gua.json`，由 `tools/rag_build.py` 的 build_D 消费。

用法：
    python tools/normalize_nihaixia.py
"""
import io
import json
import os
import re
import subprocess

# ---- 项目根：支持 HTLB_ROOT 覆盖，否则按本文件深度自动上溯 ----
if "HTLB_ROOT" in os.environ:
    ROOT = os.environ["HTLB_ROOT"]
else:
    ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

RAW = os.path.join(ROOT, "datasets", "raw")
NORM = os.path.join(ROOT, "datasets", "normalized")
REPO = os.path.join(RAW, "nihaixia")
URL = "https://github.com/jangviktor-web/nihaixia"
MODULE_FILE = os.path.join(REPO, "modules", "09_zhenjiu_bencao.md")

LOG = []

def w(s=""):
    LOG.append(str(s))
    print(str(s), flush=True)

def git_head(repo):
    try:
        p = subprocess.run("git rev-parse HEAD", cwd=repo, capture_output=True,
                           text=True, shell=True, encoding="utf-8", errors="replace")
        return p.stdout.strip() or "n/a"
    except Exception:
        return "n/a"

def git_time(repo):
    try:
        p = subprocess.run("git log -1 --format=%cI", cwd=repo, capture_output=True,
                           text=True, shell=True, encoding="utf-8", errors="replace")
        return p.stdout.strip() or "n/a"
    except Exception:
        return "n/a"

def section(text, start_pat, end_pat):
    """取 [start_pat, end_pat) 之间的文本。用 re.M 支持多行开头的锚点。

    注意：end_pat 从 start 匹配**之后**开始找，否则 `^###` 会匹配到 start 自身
    而返回空串。
    """
    a = re.search(start_pat, text, re.M)
    if not a:
        return ""
    rest = text[a.end():]
    b = re.search(end_pat, rest, re.M)
    return text[a.start():a.end()] + (rest[:b.start()] if b else rest)

def _gua_alias(name: str) -> str:
    """卦名 → 口语简称。

    八纯卦（卦名含「为」，如 乾为天/坤为地）取**首字**：乾卦、坤卦…
    其余六十四卦取**末字**：地天泰→泰卦、水雷屯→屯卦、火水未济→济卦。
    """
    if "为" in name:
        return name[0] + "卦"
    return name[-1] + "卦"

def parse_table_rows(seg):
    """解析 markdown 表格数据行（跳过表头与分隔行）"""
    rows = []
    for line in seg.split("\n"):
        line = line.strip()
        if not line.startswith("|"):
            continue
        if re.match(r"^\|[\s\-:|]+\|$", line):      # 分隔行
            continue
        cells = [c.strip() for c in line.strip("|").split("|")]
        rows.append(cells)
    return rows

def main():
    os.makedirs(NORM, exist_ok=True)

    w("=" * 74)
    w("D 模块：五行卦象（倪海厦天纪体系）")
    w("=" * 74)

    if not os.path.exists(MODULE_FILE):
        raise SystemExit("缺少源文件：%s" % MODULE_FILE)

    text = io.open(MODULE_FILE, encoding="utf-8", errors="replace").read()
    w("源文件：%s（%d 字符）" % (os.path.relpath(MODULE_FILE, ROOT), len(text)))

    # ---------------- 1. 十四主星 ----------------
    seg = section(text, r"^### 十四主星", r"^### ")
    rows = parse_table_rows(seg)
    stars = {}
    for cells in rows:
        if len(cells) < 3:
            continue
        name = cells[0].replace("*", "").strip()
        if name in ("星曜", ""):
            continue
        stars[name] = {"五行": cells[1], "特性": cells[2]}
    w("\n[1] 十四主星：%d 条" % len(stars))

    # ---------------- 2. 十二宫位 ----------------
    seg = section(text, r"^### 十二宫位", r"^### ")
    rows = parse_table_rows(seg)
    palaces = {}
    for cells in rows:
        if len(cells) < 2:
            continue
        name = cells[0].replace("*", "").strip()
        if name in ("宫位", ""):
            continue
        palaces[name] = {"主管": cells[1]}
    w("[2] 十二宫位：%d 条" % len(palaces))

    # ---------------- 3. 六十四卦人事应用 ----------------
    seg = section(text, r"^### 六十四卦人事应用", r"^---")
    rows = parse_table_rows(seg)
    hexagrams = []
    for cells in rows:
        if len(cells) < 4:
            continue
        if not cells[0].strip().isdigit():
            continue
        hexagrams.append({
            "no": int(cells[0]),
            "name": cells[1].replace("*", "").strip(),
            "symbol": cells[2].strip(),
            "usage": cells[3].strip(),
            # 卦名口语简称：八纯卦（含「为」）取首字，其余取末字
            #   乾为天→乾卦 / 坤为地→坤卦 / 地天泰→泰卦 / 水雷屯→屯卦
            "alias": _gua_alias(cells[1].replace("*", "").strip()),
        })
    w("[3] 六十四卦：%d 条" % len(hexagrams))

    # ---------------- 4. 地理五要 ----------------
    seg = section(text, r"^### 地理五要", r"^## |^---")
    geomancy = {}
    for line in seg.split("\n"):
        m = re.match(r"^-\s*\*\*([^*]+)\*\*\s*[：:]\s*(.+)$", line.strip())
        if m:
            geomancy[m.group(1).strip()] = m.group(2).strip()
    w("[4] 地理五要：%d 条" % len(geomancy))

    # ---------------- 5. 泰卦精解 ----------------
    seg = section(text, r"^### 泰卦精解", r"^### 倪海厦论易经")
    tai = re.sub(r"\n{3,}", "\n\n", seg).strip()
    w("[5] 泰卦精解：%d 字符" % len(tai))

    # ---------------- 6. 阴阳五行基础（针灸段）----------------
    seg = section(text, r"^### 十二经纳天干地支歌", r"^### 五脏逼毒法")
    wuxing_basis = re.sub(r"\n{3,}", "\n\n", seg).strip()
    w("[6] 阴阳五行基础（天干地支歌）：%d 字符" % len(wuxing_basis))

    # ---------------- 汇总 ----------------
    w("")
    w("=" * 74)
    w("统计")
    w("=" * 74)
    w("  十四主星   %d" % len(stars))
    w("  十二宫位   %d" % len(palaces))
    w("  六十四卦   %d" % len(hexagrams))
    w("  地理五要   %d" % len(geomancy))
    w("  泰卦精解   %s" % ("有" if tai else "缺"))
    w("  五行基础   %s" % ("有" if wuxing_basis else "缺"))

    # 校验：64 卦必须齐
    if len(hexagrams) != 64:
        w("  ⚠ 六十四卦应为 64 条，实得 %d" % len(hexagrams))

    D = {
        "module": "D",
        "name": "五行卦象（倪海厦《天纪》体系）",
        "upstream": {
            "repo": URL,
            "license": "MulanPSL-2.0（README 声明；仓库内未见 LICENSE 文件，商用前需自行核实）",
            "license_file_present": False,
            "local_repo": os.path.join("datasets", "raw", "nihaixia"),
            "source_file": "modules/09_zhenjiu_bencao.md（天纪体系段）",
            "commit": git_head(REPO),
            "commit_time": git_time(REPO),
        },
        "stats": {
            "stars": len(stars),
            "palaces": len(palaces),
            "hexagrams": len(hexagrams),
            "geomancy": len(geomancy),
            "total_records": len(stars) + len(palaces) + len(hexagrams)
                             + len(geomancy) + (1 if tai else 0)
                             + (1 if wuxing_basis else 0),
        },
        "tables": {
            "十四主星": stars,
            "十二宫位": palaces,
            "地理五要": geomancy,
        },
        "hexagrams": hexagrams,
        "notes": {
            "泰卦精解": tai,
            "阴阳五行基础": wuxing_basis,
        },
        "capabilities": {
            "五行配星": "十四主星各配五行（土/木/火/金/水）",
            "六十四卦": "64 卦 ×（卦名 / 卦象符号 / 人事应用）",
            "阳宅应用": "卦象配阳宅格局（地脉道）",
            "地理五要": "龙/穴/砂/水/向",
            "阴阳五行基础": "天干地支纳五行、五输穴配五行",
        },
        "caveats": [
            "内容为倪海厦个人中医与命理观点，属传统术数，非客观事实",
            "六十四卦「人事应用」为倪师人间道解读，非《易经》原文",
            "协议文件缺失：README 声明 MulanPSL-2.0 但仓库内无 LICENSE",
        ],
    }

    p = os.path.join(NORM, "D_wuxing_gua.json")
    json.dump(D, io.open(p, "w", encoding="utf-8"), ensure_ascii=False)
    w("\n[OK] %s  (%.2f MB)" % (p, os.path.getsize(p) / 1048576.0))

    io.open(os.path.join(ROOT, "tools", "_normalize_nihaixia.log"), "w",
            encoding="utf-8").write("\n".join(LOG))

    return 1 if len(hexagrams) != 64 else 0

if __name__ == "__main__":
    raise SystemExit(main())
