# -*- coding: utf-8 -*-
import os, sys, json
os.environ.setdefault("HTLB_MINI_TIMEOUT_STATUS", "2")
sys.path.insert(0, r"E:\Projects\HTLB-Platform\tools")
import mini_agent as M

e = M.MiniEngine()
CASES = ["今年适合换工作吗", "财运怎么样", "感情一直不顺怎么办", "该不该买房", "被裁员了怎么办"]
PROFILE = {"birth": "1990-05-15 14:30", "gender": "male", "longitude": 116.4}

for q in CASES:
    pan, chart, ev = e._gather(q, PROFILE)
    print("=" * 74)
    print("Q:", q, "| cleaned:", repr(M.clean_question(q)))
    print("  expanded:", M.expand_question(M.clean_question(q))[:90])
    for c in ev:
        print("   [%-1s] %7.2f  %s" % (c.get("module"), c.get("score") or 0, c["title"][:56]))
    msgs, kept = e._compose(q, [], pan, ev)
    print("  -> %d msgs, total %d chars, %d kept citations" %
          (len(msgs), sum(len(m["content"]) for m in msgs), len(kept)))
