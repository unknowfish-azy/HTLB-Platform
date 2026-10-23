# -*- coding: utf-8 -*-
"""三合一智能体 —— 数据集归一化导出

输入：datasets/raw/*（公开开源仓库浅克隆） + 本地已结构化的人生指南条目
输出：datasets/normalized/{A_lifeguide,B_sbti,C_bazi}.json + MANIFEST.json

原则（REA/AI-PI）：不编造任何条目，只做搬运与结构归一；每条数据保留来源字段。
"""
import os, json, ast, hashlib, subprocess, datetime

# ---- 项目根：支持 HTLB_ROOT 覆盖，否则按本文件深度自动上溯 ----
if "HTLB_ROOT" in os.environ:
    ROOT = os.environ["HTLB_ROOT"]
else:
    ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

RAW = os.path.join(ROOT, "datasets", "raw")
NORM = os.path.join(ROOT, "datasets", "normalized")
os.makedirs(NORM, exist_ok=True)

LOG = []
def log(s=""):
    LOG.append(str(s)); print(str(s))

def sha256(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()[:16]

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

NOW = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
manifest = {"generated_at": NOW, "root": ROOT, "sources": [], "modules": {}}

# ==========================================================
# A 模块：高性价比人生指南
# ==========================================================
log("=" * 72)
log("[A] 高性价比人生指南")
log("=" * 72)

entries = json.load(open(os.path.join(ROOT, "data", "htlb_entries.json"), encoding="utf-8"))
sections = json.load(open(os.path.join(ROOT, "data", "htlb_sections.json"), encoding="utf-8"))
sync_meta = json.load(open(os.path.join(ROOT, "data", "sync_meta.json"), encoding="utf-8"))
log("  entries=%d  sections=%d" % (len(entries), len(sections)))
log("  entry keys: %s" % list(entries[0].keys()))
log("  section keys: %s" % list(sections[0].keys()))
ek = set(entries[0].keys())
sec_no_key = "section_no" if "section_no" in ek else ("section" if "section" in ek else None)
log("  section_no field in entry: %s" % sec_no_key)

sec_map = {}
for s in sections:
    sec_map[s.get("section_no")] = s

# 统计
grade_cnt, scope_cnt, ratio_cnt = {}, {}, {}
for e in entries:
    grade_cnt[e.get("grade", "?")] = grade_cnt.get(e.get("grade", "?"), 0) + 1
    scope_cnt[e.get("scope", "?")] = scope_cnt.get(e.get("scope", "?"), 0) + 1
    ratio_cnt[e.get("ratio", "?")] = ratio_cnt.get(e.get("ratio", "?"), 0) + 1
dispute = sum(1 for e in entries if e.get("dispute") or e.get("争议"))

A = {
    "module": "A",
    "name": "高性价比人生指南（人生优化算法）",
    "upstream": {
        "repo": "https://github.com/eternity4719/HowToLiveBetter",
        "license": "正文 CC BY 4.0（代码见 LICENSE-CODE）",
        "local_repo": r"E:\Projects\HowToLiveBetter",
        "commit": git_head(r"E:\Projects\HowToLiveBetter"),
        "commit_time": git_time(r"E:\Projects\HowToLiveBetter"),
    },
    "stats": {
        "sections": len(sections), "entries": len(entries),
        "by_grade": grade_cnt, "by_scope": scope_cnt, "by_ratio": ratio_cnt,
        "disputed": dispute,
    },
    "schema": {
        "entry": list(entries[0].keys()),
        "section": list(sections[0].keys()),
    },
    "sections": sections,
    "entries": entries,
}
pA = os.path.join(NORM, "A_lifeguide.json")
json.dump(A, open(pA, "w", encoding="utf-8"), ensure_ascii=False)
log("  [OK] %s  (%.2f MB)" % (pA, os.path.getsize(pA) / 1048576.0))
log("  grades=%s" % grade_cnt)

manifest["sources"].append({
    "module": "A", "name": A["name"], "upstream": A["upstream"]["repo"],
    "license": A["upstream"]["license"], "commit": A["upstream"]["commit"],
    "records": len(entries), "files": os.path.relpath(pA, ROOT),
})
manifest["modules"]["A"] = {
    "file": "normalized/A_lifeguide.json",
    "records": "%d 节 / %d 条" % (len(sections), len(entries)),
    "用途": "策略层：给出最高性价比的人生最优解（含成本、证据等级、出处）",
}

# ==========================================================
# B 模块：SBTI 赛博人格测试
# ==========================================================
log("")
log("=" * 72)
log("[B] SBTI 赛博人格测试")
log("=" * 72)

SB = os.path.join(RAW, "SBTI")
q = json.load(open(os.path.join(SB, "data", "questions.json"), encoding="utf-8"))
dim = json.load(open(os.path.join(SB, "data", "dimensions.json"), encoding="utf-8"))
typ = json.load(open(os.path.join(SB, "data", "types.json"), encoding="utf-8"))
cfg = json.load(open(os.path.join(SB, "data", "config.json"), encoding="utf-8"))
engine_src = open(os.path.join(SB, "src", "engine.js"), encoding="utf-8").read()

log("  questions: main=%d special=%d" % (len(q.get("main", [])), len(q.get("special", []))))
log("  dimensions: models=%d order=%d definitions=%d" % (
    len(dim.get("models", {})), len(dim.get("order", [])), len(dim.get("definitions", {}))))
log("  types: standard=%d special=%d" % (len(typ.get("standard", [])), len(typ.get("special", []))))
log("  config=%s" % json.dumps(cfg, ensure_ascii=False))

# 维度-题目覆盖校验（AI-PI 确定性槽位：逐项核对，不跳项）
cover = {}
for item in q.get("main", []):
    cover[item["dim"]] = cover.get(item["dim"], 0) + 1
missing = [d for d in dim.get("order", []) if cover.get(d, 0) != 2]
log("  维度题目覆盖：%s" % {k: cover.get(k, 0) for k in dim.get("order", [])})
log("  异常维度（非2题）：%s" % (missing or "无"))

# 类型 pattern 校验
bad = []
for t in typ.get("standard", []):
    pat = t.get("pattern", "").replace("-", "")
    if len(pat) != 15 or set(pat) - set("LMH"):
        bad.append((t.get("code"), t.get("pattern")))
log("  pattern 非法的类型：%s" % (bad or "无"))

codes = [t["code"] for t in typ.get("standard", [])]
log("  25 种人格代码：%s" % codes)

B = {
    "module": "B",
    "name": "SBTI 赛博人格测试",
    "upstream": {
        "repo": "https://github.com/pingfanfan/SBTI",
        "origin": "B站UP主 @蛆肉儿串儿 原创，社区整理开源",
        "license": "MIT（LICENSE 已随仓库落地）",
        "commit": git_head(SB), "commit_time": git_time(SB),
    },
    "stats": {
        "questions_main": len(q.get("main", [])),
        "questions_special": len(q.get("special", [])),
        "models": len(dim.get("models", {})),
        "dimensions": len(dim.get("order", [])),
        "types_standard": len(typ.get("standard", [])),
        "types_special": len(typ.get("special", [])),
        "dimension_question_coverage": {k: cover.get(k, 0) for k in dim.get("order", [])},
        "invalid_patterns": bad,
    },
    "models": dim.get("models", {}),
    "dimension_order": dim.get("order", []),
    "dimensions": dim.get("definitions", {}),
    "types_standard": typ.get("standard", []),
    "types_special": typ.get("special", []),
    "questions": q,
    "config": cfg,
    "engine_js": engine_src,
    "algorithm": {
        "step1": "calcDimensionScores：同维度 2 题分值求和（每题 1/2/3）",
        "step2": "scoresToLevels：按 config.scoring.levelThresholds 转 L(2-3)/M(4)/H(5-6)",
        "step3": "matchType：L/M/H 转 1/2/3，与类型 pattern 逐维求曼哈顿距离 distance=Σ|u-t|，maxDistance=30",
        "step4": "similarity = round((1 - distance/30) * 100)；排序 distance↑ → exact↓ → similarity↓",
        "step5": "特殊覆盖：drinkGate 命中 → DRUNK；best.similarity<60 → HHHH 傻乐者兜底",
    },
}
pB = os.path.join(NORM, "B_sbti.json")
json.dump(B, open(pB, "w", encoding="utf-8"), ensure_ascii=False)
log("  [OK] %s  (%.2f MB)" % (pB, os.path.getsize(pB) / 1048576.0))

manifest["sources"].append({
    "module": "B", "name": B["name"], "upstream": B["upstream"]["repo"],
    "license": B["upstream"]["license"], "commit": B["upstream"]["commit"],
    "records": B["stats"]["types_standard"] + B["stats"]["types_special"],
    "files": os.path.relpath(pB, ROOT),
})
manifest["modules"]["B"] = {
    "file": "normalized/B_sbti.json",
    "records": "30 题 + 15 维度 + 27 人格",
    "用途": "后天层：性格人设、思维 bug、社交雷点、适配赛道",
}

# ==========================================================
# C 模块：开源八字命理
# ==========================================================
log("")
log("=" * 72)
log("[C] 开源生辰八字命理")
log("=" * 72)

def literal_consts(py_path, upper_only=False, also_class=False):
    """用 AST 提取模块级（可选类体内）可字面求值的常量"""
    src = open(py_path, encoding="utf-8").read()
    try:
        tree = ast.parse(src)
    except SyntaxError as e:
        return {}, "SyntaxError: %r" % e
    res = {}
    bodies = [(tree.body, "")]
    if also_class:
        for n in tree.body:
            if isinstance(n, ast.ClassDef):
                bodies.append((n.body, n.name + "."))
    for body, prefix in bodies:
        for node in body:
            if isinstance(node, ast.Assign):
                for t in node.targets:
                    if not isinstance(t, ast.Name):
                        continue
                    name = t.id
                    if upper_only and not name.isupper():
                        continue
                    try:
                        val = ast.literal_eval(node.value)
                    except Exception:
                        continue
                    # 只收非空容器与标量；空 dict/list 无信息量，跳过
                    if isinstance(val, (dict, list, tuple)) and len(val) == 0:
                        continue
                    res[prefix + name] = val
    return res, None

C_FILES = {
    "bazi-pan-skill": [
        ("chinese-metaphysics-skills/bazi-pan-skill/scripts/bazi_pan.py", True, True),
        ("chinese-metaphysics-skills/bazi-pan-skill/scripts/shen_sha_enhancer.py", True, True),
        ("chinese-metaphysics-skills/bazi-pan-skill/scripts/xing_chong_he_hai.py", True, True),
        ("chinese-metaphysics-skills/bazi-pan-skill/scripts/liu_yue.py", True, True),
        ("chinese-metaphysics-skills/bazi-pan-skill/scripts/comprehensive_score.py", True, True),
    ],
    "tianji": [
        ("tianji/src/tianji/calendar/heavenly_stems.py", False, True),
        ("tianji/src/tianji/calendar/earthly_branches.py", False, True),
        ("tianji/src/tianji/calendar/solar_terms.py", False, True),
        ("tianji/src/tianji/calendar/stem_branch.py", False, True),
        ("tianji/src/tianji/bazi/ten_gods.py", False, True),
        ("tianji/src/tianji/bazi/five_elements.py", False, True),
        ("tianji/src/tianji/bazi/day_master.py", False, True),
        ("tianji/src/tianji/bazi/luck_pillars.py", False, True),
        ("tianji/src/tianji/bazi/relationships.py", False, True),
        ("tianji/src/tianji/ziwei/stars.py", False, True),
    ],
    "tianzhi-core": [
        ("tianzhi-core/tianzhi_core/bazi/yongshen.py", False, True),
        ("tianzhi-core/tianzhi_core/bazi/tiaohou.py", False, True),
        ("tianzhi-core/tianzhi_core/bazi/shensha.py", False, True),
        ("tianzhi-core/tianzhi_core/bazi/geju.py", False, True),
        ("tianzhi-core/tianzhi_core/bazi/shishen.py", False, True),
        ("tianzhi-core/tianzhi_core/bazi/score.py", False, True),
        ("tianzhi-core/tianzhi_core/calendar/jieqi.py", False, True),
        ("tianzhi-core/tianzhi_core/catalog.py", False, True),
    ],
}

def sanitize(o):
    """把 tuple 键 / tuple / set 转成 JSON 可序列化的形态"""
    if isinstance(o, dict):
        nd = {}
        for k, v in o.items():
            if isinstance(k, tuple):
                nk = "|".join(str(x) for x in k)
            elif isinstance(k, (str, int, float, bool)) or k is None:
                nk = k
            else:
                nk = str(k)
            nd[nk] = sanitize(v)
        return nd
    if isinstance(o, (list, tuple)):
        return [sanitize(x) for x in o]
    if isinstance(o, set):
        return sorted(sanitize(x) for x in o)
    return o

tables = {}
table_index = {}
total_consts = 0
for proj, files in C_FILES.items():
    for rel, upper_only, also_class in files:
        fp = os.path.join(RAW, rel.replace("/", os.sep))
        if not os.path.exists(fp):
            log("  [MISS] %s" % rel); continue
        consts, err = literal_consts(fp, upper_only, also_class)
        if err:
            log("  [ERR]  %s -> %s" % (rel, err)); continue
        for k, v in consts.items():
            key = "%s::%s" % (proj, k)
            tables[key] = v
            table_index[key] = {
                "project": proj, "const": k, "file": rel,
                "type": type(v).__name__,
                "size": len(v) if hasattr(v, "__len__") else 1,
            }
        total_consts += len(consts)
        log("  [%s] %-58s consts=%d" % (proj, rel.split("/")[-1], len(consts)))

log("  ---- 常量表合计：%d 张 ----" % total_consts)

# 关键表存在性核验（确定性槽位）
KEY = ["bazi-pan-skill::TIAN_GAN", "bazi-pan-skill::DI_ZHI", "bazi-pan-skill::GAN_WUXING",
       "bazi-pan-skill::ZHI_WUXING", "bazi-pan-skill::ZHI_CANG_GAN", "bazi-pan-skill::SHI_SHEN",
       "bazi-pan-skill::LIU_SHI_JIA_ZI", "bazi-pan-skill::JIE_QI", "bazi-pan-skill::GE_JU_RULES",
       "bazi-pan-skill::YONG_SHEN_RULES", "bazi-pan-skill::SHEN_SHA"]
present = {k: (k in tables) for k in KEY}
log("  关键表核验：%s" % present)

repos_c = []
for nm, url in (("tianji", "https://github.com/Zijian-Ni/tianji"),
                ("chinese-metaphysics-skills", "https://github.com/dglijin-oss/chinese-metaphysics-skills"),
                ("tianzhi-core", "https://github.com/zaoxu001/tianzhi-core")):
    d = os.path.join(RAW, nm)
    repos_c.append({
        "name": nm, "url": url, "commit": git_head(d), "commit_time": git_time(d),
        "license_file": os.path.exists(os.path.join(d, "LICENSE")),
    })

C = {
    "module": "C",
    "name": "开源生辰八字命理（排盘 / 喜用神 / 流年）",
    "upstream_repos": repos_c,
    "extra_dependency": {
        "name": "lunar-python（寿星天文历）",
        "note": "本机 venv 已装，tianzhi-core 亦依赖它做历法底座",
    },
    "stats": {
        "tables": total_consts,
        "repos": len(repos_c),
        "key_tables_present": present,
    },
    "table_index": sanitize(table_index),
    "tables": sanitize(tables),
    "capabilities": {
        "四柱排盘": "年柱/月柱/日柱/时柱（立春定年、节气定月、真太阳时可选）",
        "十神": "比肩 劫财 食神 伤官 偏财 正财 七杀 正官 偏印 正印",
        "五行": "天干/地支五行、藏干、力量加权、缺失检测",
        "格局": "正官格 七杀格 食神格 等（GE_JU_RULES）",
        "喜用神": "调候(穷通宝鉴) + 扶抑 + 通关 + 病药（YONG_SHEN_RULES / tiaohou.py / yongshen.py）",
        "神煞": "天乙贵人 文昌 驿马 桃花 华盖 将星 天德 月德 禄神 羊刃 等（shen_sha_enhancer.py）",
        "大运": "顺逆起运、起运年龄、逐步十神",
        "流年流月": "十年流年干支/十神/纳音；流月（liu_yue.py）",
        "刑冲合害": "xing_chong_he_hai.py",
        "综合评分": "comprehensive_score.py / score.py",
    },
}
pC = os.path.join(NORM, "C_bazi.json")
json.dump(C, open(pC, "w", encoding="utf-8"), ensure_ascii=False)
log("  [OK] %s  (%.2f MB)" % (pC, os.path.getsize(pC) / 1048576.0))

manifest["sources"].append({
    "module": "C", "name": C["name"],
    "upstream": [r["url"] for r in repos_c],
    "license": "各仓库 LICENSE（tianji / tianzhi-core / bazi-pan-skill 均为开源协议）",
    "commit": {r["name"]: r["commit"] for r in repos_c},
    "records": total_consts, "files": os.path.relpath(pC, ROOT),
})
manifest["modules"]["C"] = {
    "file": "normalized/C_bazi.json",
    "records": "%d 张命理常量表 / 3 个仓库" % total_consts,
    "用途": "先天层：五行、喜用神、先天天赋与短板、大运流年",
}

# ==========================================================
# D 模块：五行卦象（倪海厦天纪体系）
# 由 tools/normalize_nihaixia.py 产出；此处只登记进 MANIFEST
# ==========================================================
pD = os.path.join(NORM, "D_wuxing_gua.json")
if os.path.exists(pD):
    D = json.load(open(pD, encoding="utf-8"))
    manifest["sources"].append({
        "module": "D", "name": D["name"], "upstream": D["upstream"]["repo"],
        "license": D["upstream"]["license"],
        "commit": D["upstream"]["commit"], "commit_time": D["upstream"]["commit_time"],
        "records": D["stats"]["total_records"], "files": os.path.relpath(pD, ROOT),
    })
    manifest["modules"]["D"] = {
        "file": "normalized/D_wuxing_gua.json",
        "records": "%d 主星 / %d 宫位 / %d 卦 / %d 地理要" % (
            D["stats"]["stars"], D["stats"]["palaces"],
            D["stats"]["hexagrams"], D["stats"]["geomancy"]),
        "用途": "五行层：五行配星、六十四卦人事应用、阳宅地理",
    }
else:
    log("  [WARN] 未找到 D_wuxing_gua.json，跳过 D 模块登记")
    log("         如需 D 模块：python tools/normalize_nihaixia.py")

# ==========================================================
# Q 模块：奇门遁甲上游仓库落地（非归一化语料，仅登记来源）
# 奇门排盘是确定性计算，已落地为 Java 薄代理 + Python 引擎，
# 不进入 RAG 检索语料；此处只登记上游仓库与校验证据。
# ==========================================================
pQ = os.path.join(ROOT, "datasets", "UPSTREAM_QIMEN.json")
if os.path.exists(pQ):
    Q = json.load(open(pQ, encoding="utf-8"))
    manifest["sources"].append({
        "module": "Q", "name": Q["name"],
        "upstream": [r["url"] for r in Q["repos"].values()],
        "license": "qfdk/qimen=MIT, oceanjustinlin/qimen=MIT, dglijin-oss/qimen-dunjia=MIT, 其余未声明",
        "commit": {k: v["commit"] for k, v in Q["repos"].items()},
        "records": 0,
        "files": "datasets/raw/{5 个奇门遁甲上游仓库}",
        "note": "奇门为确定性计算模块，不进 RAG；见 docs/qimen-module.md",
    })
    manifest["modules"]["Q"] = {
        "file": "raw/ (5 个奇门遁甲上游仓库整仓保留) + UPSTREAM_QIMEN.json",
        "records": "5 仓库（1 个已实跑校验通过，4 个仅落地）",
        "用途": "奇门层：排盘引擎上游来源（计算走 Java+Python，非检索）",
    }
else:
    log("  [WARN] 未找到 datasets/UPSTREAM_QIMEN.json，跳过 Q 模块登记")

# ==========================================================
# MANIFEST
# ==========================================================
manifest["fusion_ready"] = {
    "formula": "最终方案 = C先天天赋上限 + B后天性格行为 + A高性价比最优策略修正",
    "A_records": len(entries), "B_types": B["stats"]["types_standard"] + B["stats"]["types_special"],
    "C_tables": total_consts,
}
pM = os.path.join(ROOT, "datasets", "MANIFEST.json")
json.dump(manifest, open(pM, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
log("")
log("[OK] MANIFEST -> %s" % pM)

open(os.path.join(ROOT, "tools", "_normalize.log"), "w", encoding="utf-8").write("\n".join(LOG))
print("DONE")
