# -*- coding: utf-8 -*-
"""奇门遁甲上游候选实跑验证（Python 侧基准真值）"""
import io
from lunar_python import Solar

OUT = []


def w(s):
    OUT.append(str(s))


for (y, mo, d, h, mi) in [(2026, 10, 20, 20, 0), (2026, 10, 20, 16, 0)]:
    s = Solar.fromYmdHms(y, mo, d, h, mi, 0)
    l = s.getLunar()
    w("=== %04d-%02d-%02d %02d:%02d ===" % (y, mo, d, h, mi))
    w("四柱: %s %s %s %s" % (l.getYearInGanZhi(), l.getMonthInGanZhi(),
                             l.getDayInGanZhi(), l.getTimeInGanZhi()))
    w("农历: %s" % l.toString())
    w("节气(prev): %s" % l.getPrevJieQi(True).getName())
    w("符头地支(推算): %s" % l.getDayInGanZhi())
    w("旬首: %s" % l.getTimeXun())
    w("")

io.open(r"E:\Projects\HTLB-Platform\tools\_qimen_truth_py.txt", "w", encoding="utf-8").write("\n".join(OUT))
print("written")
