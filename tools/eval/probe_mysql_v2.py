# -*- coding: utf-8 -*-
"""MySQL 通道查询侧改造：候选方案横评（v2）。

v1 已证明三件事：
  1. raw 整句零结果率 87.5%（README 数字复现）；
  2. 查询侧 bigram 把零结果率打到 0%，Recall@5 0.083 -> 0.938；
  3. unigram 逐字 100% 零结果 -> 索引 token 大小为 2，方案必须对齐 bigram。

但 bigram 的 Top1（0.562）明显低于人工拆词 tokens（0.771）：切出来的
「我想 / 想知 / 道怎」这类虚词 bigram 参与 OR，稀释了排序。
本脚本横评四种改良方案，目标是把精度追回 tokens 水平：

  A bigram_raw     全量 bigram（v1 基线）
  B bigram_stop    去掉虚词 bigram（虚词表复用 RAG 侧 _STOP 并扩展）
  C bigram_syn     bigram + 虚词过滤 + 复用 RAG 的 _SYN 同义词扩展
  D tokens_bigram  人工 tokens 再 bigram 化（能力上界参考，非可落地方案）

只做 HTTP 读取，不改库、不改后端代码。
用法：python -X utf8 tools/eval/probe_mysql_v2.py
输出：data/probe_mysql_v2.json
"""
import io
import json
import os
import re
import sys
import time
import urllib.parse
import urllib.request

# ---- 项目根：支持 HTLB_ROOT 覆盖，否则按本文件深度自动上溯 ----
if "HTLB_ROOT" in os.environ:
    ROOT = os.environ["HTLB_ROOT"]
else:
    ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

BASE = "http://localhost:8088"
CASES = os.path.join(ROOT, "data", "eval_cases_semantic.json")
OUT = os.path.join(ROOT, "data", "probe_mysql_v2.json")
CJK = r"\u4e00-\u9fff"

# 虚词：单字直接丢；双字 bigram 两字皆虚词时也丢（与 RAG 侧同一判据）
_STOP = set("的了是在有和就不也都而要会能对着与及吗呢吧啊哦很太最更")

# 生活类口语 -> 语料用词（取自 tools/rag_search.py 的 _SYN，保持一致）
_SYN = {
    "换工作": "跳槽 离职 转岗 换岗 辞职",
    "跳槽": "离职 换岗 辞职 转行",
    "找工作": "求职 应聘 面试 offer",
    "失业": "裁员 被裁 待业 找工作",
    "裁员": "被裁 经济补偿 离职",
    "创业": "做生意 开公司 个体户",
    "升职": "晋升 加薪 涨工资",
    "加班": "过劳 工时 熬夜 夜班",
    "同事": "领导 职场 单位",
    "分手": "离婚 失恋 分开",
    "离婚": "分居 婚姻 离异",
    "相亲": "介绍对象 认识人 约会",
    "结婚": "婚礼 领证 婚姻 婚育",
    "异地": "异地恋 远距离",
    "表白": "追求 告白 喜欢的人",
    "缺钱": "没钱 穷 省钱 收入低",
    "存钱": "储蓄 存款 攒钱",
    "理财": "投资 基金 股票 存款",
    "欠债": "负债 借钱 贷款 还钱",
    "买房": "购房 房贷 房价 首付",
    "租房": "押金 中介 房东 合同",
    "工资": "收入 薪资 报酬",
    "生病": "看病 就医 症状 挂号",
    "体检": "筛查 检查 早筛",
    "失眠": "睡眠 睡不着 熬夜",
    "抑郁": "情绪 心理 自杀念头 心理咨询",
    "情绪崩溃": "抑郁 心理 自杀念头 心理咨询 热线",
    "撑不住": "崩溃 抑郁 心理 自杀念头",
    "几点睡": "睡眠 作息 规律 熬夜",
    "减肥": "减重 体重 肥胖 瘦身",
    "生病住院": "住院 手术 医保 报销",
    "考研": "研究生 升学 读研",
    "留学": "出国 海外 雅思 签证",
    "高考": "志愿 填志愿 大学",
    "选专业": "专业 就业前景 学科",
    "考证": "证书 资格 技能",
    "生孩子": "怀孕 生育 备孕 产检",
    "养老": "老人 父母 赡养 晚年",
    "带娃": "育儿 孩子 幼儿园",
    "财运": "钱 省钱 存钱 理财 收入 投资 欠债 工资",
    "偏财": "投资 副业 投机 收入",
    "正财": "工资 收入 固定工作",
    "事业": "工作 职业 跳槽 升职 创业 单位",
    "官运": "公职 编制 晋升 管理",
    "姻缘": "结婚 恋爱 相亲 婚姻 对象",
    "桃花": "恋爱 相亲 异性 交往 约会",
    "婚姻": "结婚 领证 夫妻 离婚",
    "学业": "考研 留学 高考 学习 专业 成绩",
    "文昌": "学习 考试 读书 专业",
    "健康": "体检 看病 筛查 身体 疾病",
    "贵人": "人脉 帮助 资源 关系",
    "小人": "职场 冲突 纠纷 欺负 算计",
    "犯太岁": "流年 不顺 谨慎",
    "破财": "花钱 损失 诈骗 被骗",
    "寿元": "长寿 寿命 死亡率 养生",
}

def stdout_utf8():
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass

def api_search(q, page_size=10):
    url = BASE + "/api/htlb/search?" + urllib.parse.urlencode(
        {"q": q, "pageNum": 1, "pageSize": page_size})
    req = urllib.request.Request(url, headers={"User-Agent": "htlb-probe"})
    data = json.loads(urllib.request.urlopen(req, timeout=20).read().decode(
        "utf-8", "replace"))
    rows = data.get("rows") or []
    return data.get("total") or 0, [r.get("entryKey") for r in rows]

def _bigrams(text):
    text = (text or "").lower()
    toks = []
    for seg in re.findall("[%s]+" % CJK, text):
        if len(seg) == 1:
            toks.append(seg)
        else:
            toks.extend(seg[i:i + 2] for i in range(len(seg) - 1))
    toks.extend(re.findall(r"[a-z0-9]+", text))
    return toks

def build_a_raw(q):
    """A：全量 bigram。"""
    return " ".join(_bigrams(q))

def build_b_stop(q):
    """B：bigram + 虚词过滤。"""
    out = []
    for t in _bigrams(q):
        if len(t) == 1 and t in _STOP:
            continue
        if len(t) == 2 and t[0] in _STOP and t[1] in _STOP:
            continue
        if t not in out:
            out.append(t)
    return " ".join(out)

def build_c_syn(q):
    """C：bigram + 虚词过滤 + 同义词扩展。"""
    extra = [v for k, v in _SYN.items() if k in q]
    text = (q + " " + " ".join(extra)) if extra else q
    return build_b_stop(text)

def build_d_tokens_bigram(tokens):
    """D：人工 tokens 再 bigram 化（上界参考）。"""
    return build_b_stop(tokens)

def rank_of(keys, expected):
    for i, k in enumerate(keys, 1):
        if k == expected:
            return i
    return None

PLANS = (
    ("A_bigram_raw", "a"),
    ("B_bigram_stop", "b"),
    ("C_bigram_syn", "c"),
    ("D_tokens_bigram", "d"),
)

def main():
    stdout_utf8()
    cases = json.load(io.open(CASES, encoding="utf-8"))
    print("语义用例 %d 条，目标 %s" % (len(cases), BASE))

    rows = []
    for idx, case in enumerate(cases, 1):
        q = case["query"]
        tokens = case.get("tokens") or q
        expected = case.get("expectedEntryKey")
        built = {
            "a": build_a_raw(q),
            "b": build_b_stop(q),
            "c": build_c_syn(q),
            "d": build_d_tokens_bigram(tokens),
        }
        row = {"id": case.get("id"), "kind": case.get("kind"), "query": q,
               "tokens": tokens, "expected": expected, "variants": {}}
        for name, key in PLANS:
            text = built[key]
            t0 = time.perf_counter()
            try:
                total, keys = api_search(text)
                err = None
            except Exception as exc:
                total, keys, err = 0, [], "%s: %s" % (type(exc).__name__, exc)
            row["variants"][name] = {
                "q": text, "total": total,
                "rank": rank_of(keys, expected),
                "latency_ms": round((time.perf_counter() - t0) * 1000, 1),
                "error": err,
            }
        rows.append(row)
        if idx % 10 == 0 or idx == len(cases):
            print("  已跑 %d/%d" % (idx, len(cases)))

    def metrics(name):
        sub = [r["variants"][name] for r in rows]
        n = len(sub)
        zero = sum(1 for v in sub if v["total"] == 0)
        hit5 = sum(1 for v in sub if v["rank"] and v["rank"] <= 5)
        top1 = sum(1 for v in sub if v["rank"] == 1)
        mrr = sum(1.0 / v["rank"] for v in sub if v["rank"]) / n
        lat = [v["latency_ms"] for v in sub]
        return {
            "total": n,
            "zeroResultRate": round(zero / n, 4),
            "recall@5": round(hit5 / n, 4),
            "top1": round(top1 / n, 4),
            "mrr@10": round(mrr, 4),
            "avgLatencyMs": round(sum(lat) / len(lat), 1),
        }

    report = {
        "generatedAt": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "base": BASE,
        "caseCount": len(rows),
        "metrics": {name: metrics(name) for name, _ in PLANS},
        "cases": rows,
    }
    with io.open(OUT, "w", encoding="utf-8") as f:
        json.dump(report, f, ensure_ascii=False, indent=2)
        f.write("\n")

    print("\nMySQL 通道改造方案横评")
    print("  %-18s %-10s %-10s %-8s %-8s %-8s"
          % ("方案", "零结果率", "recall@5", "top1", "MRR", "延迟ms"))
    for name, _ in PLANS:
        m = report["metrics"][name]
        print("  %-18s %-10.1f%% %-10.3f %-8.3f %-8.3f %-8.1f"
              % (name, m["zeroResultRate"] * 100, m["recall@5"],
                 m["top1"], m["mrr@10"], m["avgLatencyMs"]))
    print("\n报告已写入: %s" % OUT)

if __name__ == "__main__":
    main()
