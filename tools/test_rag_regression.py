# -*- coding: utf-8 -*-
"""RAG 路由 / 日期 / 上下文装配回归测试。

不依赖 LLM、不写数据库；直接运行：
    python tools/test_rag_regression.py
"""
import os
import sqlite3
import sys
import unittest
from datetime import date

_HERE = os.path.dirname(os.path.abspath(__file__))
if _HERE not in sys.path:
    sys.path.insert(0, _HERE)

import mini_agent
import rag_search


class RagRegression(unittest.TestCase):
    def test_relative_week_start(self):
        base = date(2026, 10, 21)  # 周三
        self.assertEqual(rag_search.resolve_relative_date("下周五", base=base), ["20261030"])
        self.assertEqual(rag_search.resolve_relative_date("本周五", base=base), ["20261023"])
        self.assertEqual(rag_search.resolve_relative_date("上周五", base=base), ["20261016"])
        self.assertEqual(rag_search.resolve_relative_date("下下周五", base=base), ["20261106"])

    def test_route_modules(self):
        self.assertEqual(rag_search.route_query("今天几点搬家好"), ["G"])
        self.assertIn("E", rag_search.route_query("帮我算一卦", "奇门师傅"))
        self.assertEqual(rag_search.route_query("今年运势怎么样"), ["C"])
        self.assertEqual(rag_search.route_query("今年运势怎么样", has_birth=True), ["C", "A"])
        self.assertEqual(rag_search.route_query("正官格是什么"), ["C"])
        self.assertEqual(rag_search.route_query("双鱼座财运怎么样"), ["F"])
        self.assertEqual(rag_search.route_query("六十四卦 乾卦"), ["H"])
        self.assertEqual(rag_search.route_query("乾为天"), ["H"])
        self.assertEqual(rag_search.route_query("潜龙勿用"), ["H"])
        self.assertEqual(rag_search.route_query("道德经第八章"), ["I"])
        self.assertEqual(rag_search.route_query("孙子兵法 谋攻"), ["J"])
        self.assertEqual(rag_search.route_query("知己知彼百战不殆"), ["J"])
        # 「孙子」也可能是孙辈，不能仅凭这两个字路由到兵法模块
        self.assertEqual(rag_search.route_query("孙子今年运势"), ["C"])
        self.assertEqual(rag_search.route_query("战国策 苏秦"), ["K"])
        self.assertEqual(rag_search.route_query("狐假虎威"), ["K"])
        self.assertEqual(rag_search.route_query("画蛇添足"), ["K"])
        self.assertEqual(rag_search.route_query("紫微斗数 命宫"), ["D"])
        self.assertEqual(rag_search.route_query("天蓬星"), ["E"])
        self.assertEqual(rag_search.route_query("生门"), ["E"])
        self.assertEqual(rag_search.route_query("生门代表什么"), ["E"])
        self.assertEqual(rag_search.route_query("自尊心低"), ["B"])
        self.assertEqual(rag_search.route_query("你好", "奇门师傅"), ["A"])

    def test_default_search_is_a_c(self):
        hits = rag_search.search("我今年运势怎么样", top_k=1)
        self.assertTrue(hits)
        self.assertIn(hits[0]["module"], ("A", "C"))

    def test_g_context_keeps_hours(self):
        hits = rag_search.search(
            "2026-10-21 几点搬家好", module="G", kind="day", top_k=1, full=True)
        self.assertEqual(hits[0]["chunk_id"], "G:DAY:2026-10-21")
        ctx = rag_search.build_context(hits)
        self.assertIn("【吉时】", ctx)
        self.assertIn("【凶时】", ctx)

    def test_a_context_keeps_source_url(self):
        hits = rag_search.search("系安全带", module="A", top_k=1)
        ctx = rag_search.build_context(hits)
        self.assertIn("出处：https://", ctx)

    def test_query_expansion_for_colloquial_a(self):
        cases = {
            "半夜情绪崩溃撑不住的时候，有什么热线可以打": "A:E:01-025",
            "每天几点睡几点起不固定，虽然凑够七小时，风险大吗": "A:E:02-013",
        }
        for query, expected in cases.items():
            hits = rag_search.search(query, module="A", top_k=1)
            self.assertTrue(hits, query)
            self.assertEqual(hits[0]["chunk_id"], expected, query)

    def test_vector_date_hard_constraint(self):
        if not rag_search.vector_status()["ready"]:
            self.skipTest("向量模型/索引未就绪")
        hits = rag_search.search_vector(
            "2026-10-21 宜忌", module="G", top_k=1)
        self.assertTrue(hits)
        self.assertEqual(hits[0]["chunk_id"], "G:DAY:2026-10-21")

    def test_b_dimension_negation_rerank(self):
        expected = "B:DIM:S1:L"
        hits = rag_search.search(
            "自尊心低", module="B", kind="dimension_level", top_k=1)
        self.assertTrue(hits)
        self.assertEqual(hits[0]["chunk_id"], expected)
        eng = mini_agent.MiniEngine()
        evidence = eng._gather("自尊心低", {})[3]
        self.assertTrue(evidence)
        self.assertEqual(evidence[0]["id"], expected)

    def test_qimen_time_parser(self):
        today = date.today().strftime("%Y-%m-%d")
        self.assertEqual(
            mini_agent._parse_qimen_when("今天下午三点排一盘").strftime("%Y-%m-%d %H:%M"),
            today + " 15:00")
        self.assertEqual(
            mini_agent._parse_qimen_when(
                "排一盘", {"qimenTime": "2026-10-21T14:30"}).strftime("%Y-%m-%d %H:%M"),
            "2026-10-21 14:30")

    def test_classic_direct_lookup(self):
        eng = mini_agent.MiniEngine()
        cases = {
            "乾卦": "H:GUA:01",
            "乾为天": "H:GUA:01",
            "道德经第八章": "I:CH:08",
            "孙子兵法谋攻": "J:CH:03",
            "知己知彼百战不殆": "J:CH:03",
            "狐假虎威": "K:SEL:楚:狐假虎威（荆宣王问群臣）",
        }
        for query, expected in cases.items():
            evidence = eng._gather(query, {}, None)[3]
            self.assertTrue(evidence, query)
            self.assertEqual(evidence[0]["id"], expected, query)

    def test_build_meta_has_provenance(self):
        con = sqlite3.connect(rag_search.DB_PATH)
        try:
            meta = dict(con.execute("SELECT k, v FROM build_meta"))
            count = con.execute("SELECT COUNT(*) FROM chunks").fetchone()[0]
            try:
                vectors = con.execute(
                    "SELECT COUNT(*) FROM chunk_embedding").fetchone()[0]
            except sqlite3.OperationalError:
                vectors = 0
        finally:
            con.close()
        for key in ("schema_version", "modules", "corpus_sha256",
                    "source_manifest_sha256", "builder_sha256"):
            self.assertTrue(meta.get(key), key)
        self.assertEqual(meta["chunks"], str(count))
        self.assertEqual(meta.get("embedding_rows", str(vectors)), str(vectors))

    def test_qimen_tool(self):
        try:
            import lunar_python  # noqa: F401
        except ImportError:
            self.skipTest("lunar-python 未安装")
        out = mini_agent.tool_qimen({"when": "2026-10-21 14:30", "method": "时家"})
        self.assertIn("奇门", out["text"])
        self.assertIn("值符", out["text"])
        self.assertIn("九宫", out["text"])
        self.assertEqual(out["raw"]["ju_num"], 6)

    def test_qimen_gather_uses_pan(self):
        try:
            import lunar_python  # noqa: F401
        except ImportError:
            self.skipTest("lunar-python 未安装")
        eng = mini_agent.MiniEngine()
        _, qimen, _, evidence, _ = eng._gather(
            "帮我算一卦", {"qimenTime": "2026-10-21 15:00"}, "奇门师傅")
        self.assertTrue(qimen)
        self.assertIn("奇门", qimen)
        self.assertTrue(any(h["module"] == "E" for h in evidence))

    def test_qimen_plus_calendar_keeps_day(self):
        try:
            import lunar_python  # noqa: F401
        except ImportError:
            self.skipTest("lunar-python 未安装")
        eng = mini_agent.MiniEngine()
        _, _, _, evidence, _ = eng._gather(
            "奇门 2026-10-21 搬家怎么办",
            {"qimenTime": "2026-10-21 15:00"}, "奇门师傅")
        ids = {h["id"] for h in evidence}
        self.assertIn("G:DAY:2026-10-21", ids)
        self.assertTrue(any(h["module"] == "E" for h in evidence))


if __name__ == "__main__":
    unittest.main(verbosity=2)
