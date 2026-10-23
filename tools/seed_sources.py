# -*- coding: utf-8 -*-
"""HTLB P0: 把 htlb_entry.sources 文本里的 URL 升级为 htlb_source / htlb_entry_source 实体。

用法：
    python -X utf8 tools/seed_sources.py            # 执行导入
    python -X utf8 tools/seed_sources.py --dry-run  # 只统计，不写库

数据源：data/htlb_entries.json（上游快照）
落库：HTLB-Platform 的 htlb_platform 库
"""
import os
import argparse
import hashlib
import io
import json
import re
from urllib.parse import urlparse

import pymysql

# ---- 项目根：支持 HTLB_ROOT 覆盖，否则按本文件深度自动上溯 ----
if "HTLB_ROOT" in os.environ:
    ROOT = os.environ["HTLB_ROOT"]
else:
    ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

DB = dict(host="127.0.0.1", port=3306, user="root", password="password",
          database="htlb_platform", charset="utf8mb4")
ENTRIES = os.path.join(ROOT, "data", "htlb_entries.json")

URL_RE = re.compile(r"https?://[^\s<>\"'）)】]+")
QUOTE_RE = re.compile(r"[「“](.+?)[」”]", re.S)

PUBLISHERS = [
    ("doi.org", "学术文献（DOI）", "academic", "INTL", 730, 60),
    ("who.int", "WHO", "who", "INTL", 365, 30),
    ("ghoapi.azureedge.net", "WHO Global Health Observatory", "data", "INTL", 365, 30),
    ("nhtsa.dot.gov", "NHTSA", "gov", "US", 365, 30),
    ("npc.gov.cn", "全国人大/国家法律法规数据库", "gov", "CN", 180, 7),
    ("flk.npc.gov.cn", "国家法律法规数据库", "gov", "CN", 180, 7),
    ("court.gov.cn", "最高人民法院", "gov", "CN", 180, 7),
    ("spp.gov.cn", "最高人民检察院", "gov", "CN", 180, 7),
    ("mohrss.gov.cn", "人力资源和社会保障部", "gov", "CN", 180, 7),
    ("nhsa.gov.cn", "国家医保局", "gov", "CN", 180, 7),
    ("nhc.gov.cn", "国家卫健委", "gov", "CN", 180, 7),
    ("chinacdc.cn", "中国疾控中心", "gov", "CN", 365, 30),
    ("chinatax.gov.cn", "国家税务总局", "gov", "CN", 180, 7),
    ("stats.gov.cn", "国家统计局", "data", "CN", 365, 30),
    ("cac.gov.cn", "国家网信办", "gov", "CN", 180, 7),
    ("mem.gov.cn", "应急管理部", "gov", "CN", 180, 7),
    ("samr.gov.cn", "市场监管总局", "gov", "CN", 180, 7),
    ("moe.gov.cn", "教育部", "gov", "CN", 180, 7),
    ("nfra.gov.cn", "国家金融监督管理总局", "gov", "CN", 180, 7),
    ("csrc.gov.cn", "中国证监会", "gov", "CN", 180, 7),
    ("gov.cn", "中国政府网", "gov", "CN", 180, 7),
    ("cdc.gov", "US CDC", "gov", "US", 365, 30),
    ("nhs.uk", "UK NHS", "gov", "UK", 365, 30),
    ("nice.org.uk", "UK NICE", "gov", "UK", 365, 30),
    ("ifrc.org", "IFRC", "who", "INTL", 365, 30),
    ("usfa.fema.gov", "USFA", "gov", "US", 365, 30),
    ("nber.org", "NBER", "academic", "US", 730, 60),
    ("pubmed.ncbi.nlm.nih.gov", "PubMed", "academic", "INTL", 730, 60),
    ("ncbi.nlm.nih.gov", "NCBI", "academic", "INTL", 730, 60),
    ("web.archive.org", "网页存档", "other", "INTL", 3650, 365),
]
ACADEMIC = ("thelancet.com", "nejm.org", "bmj.com", "jamanetwork.com",
            "sciencedirect.com", "springer.com", "nature.com", "cochrane.org",
            "nytimes.com", "bbc.com")
TRAILING = ".,;；，。、）)】]}》>\"'"

def classify(host):
    h = host.lower()
    for key, publisher, doc_type, juris, ttl, freq in PUBLISHERS:
        if key == "gov.cn":
            if h in ("gov.cn", "www.gov.cn"):
                return publisher, doc_type, juris, ttl, freq
            continue
        if h == key or h.endswith("." + key):
            return publisher, doc_type, juris, ttl, freq
    if h.endswith(".gov.cn") or h.endswith(".gov"):
        return ("地方政府/部门" if ".gov.cn" in h else host), "gov", "CN", 180, 7
    for key in ACADEMIC:
        if h.endswith(key):
            return host, "academic", "INTL", 730, 60
    return host, "other", "other", 365, 30

def norm_url(u):
    u = u.strip().strip(TRAILING)
    return u

def sha256(s):
    return hashlib.sha256(s.encode("utf-8")).hexdigest()

def clean_citation(chunk):
    text = URL_RE.sub(" ", chunk)
    text = text.replace("<", " ").replace(">", " ")
    text = re.sub(r"\s+", " ", text)
    text = text.strip().strip("：:；;，,。. ")
    return text[:2000]

def extract_title(chunk):
    text = clean_citation(chunk)
    if not text:
        return ""
    return text[-500:]

def extract_quote(chunk):
    m = QUOTE_RE.search(chunk)
    if not m:
        return None
    return re.sub(r"\s+", " ", m.group(1)).strip()[:2000]

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()

    data = json.load(io.open(ENTRIES, encoding="utf-8"))
    if len(data) != 765:
        print("WARN 上游条目数不是 765:", len(data))

    conn = pymysql.connect(**DB, cursorclass=pymysql.cursors.DictCursor)
    cur = conn.cursor()
    cur.execute("select id, entry_key from htlb_entry")
    id_by_key = {r["entry_key"]: r["id"] for r in cur.fetchall()}

    sources = {}          # url_hash -> dict
    links = []            # (entry_key, entry_id, url_hash, citation, quote)
    for item in data:
        key = item.get("entry_key") or ("s%02de%02d" % (int(item.get("section_no") or 0), int(item.get("entry_no") or 0)))
        entry_id = id_by_key.get(key)
        if not entry_id:
            continue
        raw = item.get("sources") or ""
        for chunk in re.split(r"[；;]", raw):
            found = URL_RE.findall(chunk)
            if not found:
                continue
            citation = clean_citation(chunk)
            quote = extract_quote(chunk)
            for u in found:
                u = norm_url(u)
                host = urlparse(u).netloc.lower()
                h = sha256(u)
                if h not in sources:
                    publisher, doc_type, juris, ttl, freq = classify(host)
                    sources[h] = dict(url=u, url_hash=h, domain=host,
                                      title=citation[:1000] or publisher,
                                      publisher=publisher, doc_type=doc_type,
                                      jurisdiction=juris, ttl_days=ttl,
                                      check_freq_days=freq)
                links.append((key, entry_id, h, citation[:2000], quote))

    print("URL 去重前 %d 条，唯一来源 %d 个" % (len(links), len(sources)))
    if args.dry_run:
        return

    # 1) 写来源
    src_id_by_hash = {}
    for h, s in sources.items():
        cur.execute("select id from htlb_source where url_hash=%s", (h,))
        row = cur.fetchone()
        if row:
            src_id_by_hash[h] = row["id"]
            cur.execute(
                """update htlb_source
                   set title=%s, publisher=%s, domain=%s
                   where id=%s""",
                (s["title"], s["publisher"], s["domain"], row["id"]))
        else:
            cur.execute(
                """insert into htlb_source
                   (url, url_hash, domain, title, publisher, doc_type, jurisdiction,
                    check_freq_days, ttl_days, status, radar_enabled)
                   values (%s,%s,%s,%s,%s,%s,%s,%s,%s,'registered',0)""",
                (s["url"], h, s["domain"], s["title"], s["publisher"], s["doc_type"],
                 s["jurisdiction"], s["check_freq_days"], s["ttl_days"]))
            src_id_by_hash[h] = cur.lastrowid

    # 2) 写条目-来源关系
    inserted = 0
    for key, entry_id, h, citation, quote in links:
        cur.execute(
            """insert into htlb_entry_source
               (entry_id, entry_key, source_id, citation_text, quote)
               values (%s,%s,%s,%s,%s)
               on duplicate key update citation_text=values(citation_text), quote=values(quote)""",
            (entry_id, key, src_id_by_hash[h], citation, quote))
        inserted += cur.rowcount

    # 3) 统计 entry_count，并挑 20 个官方来源进雷达
    cur.execute("""update htlb_source s set entry_count =
                   (select count(*) from htlb_entry_source es where es.source_id=s.id)""")
    cur.execute("""select s.id, s.domain, s.doc_type, s.entry_count
                   from htlb_source s
                   where s.doc_type <> 'academic' and s.domain <> 'web.archive.org'
                   order by s.entry_count desc, s.id asc""")
    radar_ids = []
    domain_count = {}
    for r in cur.fetchall():
        if domain_count.get(r["domain"], 0) >= 2:
            continue
        radar_ids.append(r["id"])
        domain_count[r["domain"]] = domain_count.get(r["domain"], 0) + 1
        if len(radar_ids) >= 20:
            break
    cur.execute("update htlb_source set radar_enabled=0, status='registered'")
    if radar_ids:
        fmt = ",".join(["%s"] * len(radar_ids))
        cur.execute("update htlb_source set radar_enabled=1, status='active' where id in (" + fmt + ")", radar_ids)

    conn.commit()

    cur.execute("select count(*) c from htlb_source")
    total_src = cur.fetchone()["c"]
    cur.execute("select count(*) c from htlb_entry_source")
    total_link = cur.fetchone()["c"]
    cur.execute("select count(*) c from htlb_source where radar_enabled=1")
    radar = cur.fetchone()["c"]
    print("完成：来源 %d 个，条目-来源关系 %d 条，雷达启用 %d 个" % (total_src, total_link, radar))
    print("雷达来源预览：")
    cur.execute("""select id, publisher, entry_count, url from htlb_source
                   where radar_enabled=1 order by entry_count desc""")
    for r in cur.fetchall():
        print("  #%d %s (%d 条) %s" % (r["id"], r["publisher"], r["entry_count"], r["url"][:100]))
    conn.close()

if __name__ == "__main__":
    main()
