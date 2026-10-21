# -*- coding: utf-8 -*-
"""
HTLB Mini 冒烟测试（无需本地模型即可跑大部分断言）。

覆盖：
  1. 工具注册表形态（MCP 形状、web_search 默认禁用，含 qimen）
  2. MiniEngine.status() 返回结构
  3. _gather 上下文装配：排盘 + 奇门盘 + 检索引用都能产出，且引用字段完整
  4. _compose 预算守卫：引用按预算截断
  5. clean/ expand 查询扩展不报错
  6. 若本地模型在线，则跑一次真实 chat 校验端到端

用法：
    python tools/mini_smoke.py
退出码：0 全部通过；1 有失败。
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import mini_agent as M

PASS, FAIL = 0, 0


def check(name, cond, detail=""):
    global PASS, FAIL
    if cond:
        PASS += 1
        print("  PASS  %s%s" % (name, ("  — " + detail) if detail else ""))
    else:
        FAIL += 1
        print("  FAIL  %s%s" % (name, ("  — " + detail) if detail else ""))


def main():
    print("== 1) 工具注册表 ==")
    tools = M.list_tools()
    check("返回 4 个工具", len(tools) == 4, "实际 %d" % len(tools))
    names = {t["name"] for t in tools}
    check("含 paipan / qimen / rag_search / web_search",
          {"paipan", "qimen", "rag_search", "web_search"} <= names)
    web = next(t for t in tools if t["name"] == "web_search")
    check("web_search 默认禁用", web.get("enabled") is False)
    paipan = next(t for t in tools if t["name"] == "paipan")
    check("paipan 声明了 inputSchema", isinstance(paipan.get("inputSchema"), dict))

    print("== 2) status() 结构 ==")
    st = M.MiniEngine().status()
    check("含 available/status/model",
          {"available", "status", "model"} <= set(st.keys()))

    print("== 3) _gather 上下文装配 ==")
    engine = M.MiniEngine()
    profile = {"birth": "1990-05-15 14:30", "gender": "male", "longitude": 116.4}
    pan_text, qtext, chart, ev, wx = engine._gather("今年适合换工作吗", profile)
    check("给了出生信息则产出命盘文本", bool(pan_text), "len=%d" % len(pan_text or ""))
    check("产出命盘摘要 chart", isinstance(chart, dict))
    check("产出五行人格 wuxing", isinstance(wx, dict) and wx.get("day_master_wuxing"),
          "日主五行=%s" % ((wx or {}).get("day_master_wuxing")))
    check("检索产出引用", len(ev) > 0, "%d 条" % len(ev))
    need = {"id", "rank", "module", "title", "source", "license", "cite", "snippet"}
    check("引用字段完整", all(need <= set(c.keys()) for c in ev))
    check("引用模块在 A/B/C 内", all(c["module"] in ("A", "B", "C") for c in ev))

    # 不给出生信息：不应有命盘与五行人格，但检索引用仍在
    pan2, qtext2, chart2, ev2, wx2 = engine._gather("财运怎么样", None)
    check("无出生信息则无命盘", not pan2 and chart2 is None)
    check("无出生信息则无五行人格", wx2 is None)
    check("无出生信息仍有检索引用", len(ev2) > 0, "%d 条" % len(ev2))

    # 奇门分支：带起局词时 _gather 应产出奇门盘文本与盘面引用
    try:
        _, qt3, _, ev3, _ = engine._gather("算一卦，看看现在该不该换工作", profile)
        check("起局问法产出奇门盘文本", bool(qt3), "len=%d" % len(qt3 or ""))
        check("奇门盘面引用进证据", any(c["module"] == "E" for c in ev3),
              "E 模块 %d 条" % sum(1 for c in ev3 if c["module"] == "E"))
    except M.MiniError as e:
        check("奇门装配不抛非预期错误", False, "[%d] %s" % (e.code, e.message))

    print("== 4) _compose 预算守卫 ==")
    msgs, kept = engine._compose("今年适合换工作吗", [], pan_text, None, ev, wuxing=wx)
    check("至少含 system + 资料 + 提问", len(msgs) >= 3)
    ctx = "\n".join(m["content"] for m in msgs)
    check("上下文含五行人格段", "五行人格" in ctx)
    total = sum(len(m["content"]) for m in msgs)
    check("总字符数在预算内 (<=6200)", total <= 6200, "total=%d" % total)
    check("引用被截断到预算内", len(kept) <= len(ev))

    print("== 5) 查询扩展 ==")
    cleaned = M.clean_question("感情一直不顺怎么办")
    expanded = M.expand_question(cleaned)
    check("clean 去噪", isinstance(cleaned, str))
    check("expand 补词", expanded != cleaned or "感情" not in expanded,
          "expanded=%r" % expanded[:60])

    print("== 6) 端到端 chat（依赖本地模型）==")
    if st.get("available"):
        try:
            r = engine.chat("今年适合换工作吗", profile=profile)
            check("chat 返回正文", bool(r.get("content")), "len=%d" % len(r.get("content") or ""))
            check("chat 返回引用", isinstance(r.get("citations"), list))
            print("     模型：%s  耗时：%s ms" % (r.get("model"), r.get("elapsedMs")))
        except M.MiniError as e:
            check("chat 未抛非预期错误", False, "[%d] %s" % (e.code, e.message))
    else:
        print("  SKIP  本地模型离线（%s），跳过真实生成；服务层 503 路径已在前端/后端测试中覆盖。"
              % st.get("detail"))

    print("\n结果：%d 通过 / %d 失败" % (PASS, FAIL))
    sys.exit(1 if FAIL else 0)


if __name__ == "__main__":
    main()
