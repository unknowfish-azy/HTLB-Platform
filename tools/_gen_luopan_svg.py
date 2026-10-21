# -*- coding: utf-8 -*-
"""生成奇门罗盘同心圆盘面 SVG（四层：地盘/人盘/天盘/神盘 + 外圈八卦方位）。"""
import math, json, os

M = json.load(open(r"E:\Projects\HTLB-Platform\datasets\normalized\luopan_model.json", encoding="utf-8"))

CX, CY = 265, 268
PAL_ANG = {"离": 0, "坤": 45, "兑": 90, "乾": 135, "坎": 180, "艮": 225, "震": 270, "巽": 315}

def pt(r, deg):
    a = math.radians(deg)
    return CX + r * math.sin(a), CY - r * math.cos(a)

def ring(r, items, start, step, cls, size, color, bold=False):
    out = []
    for i, it in enumerate(items):
        x, y = pt(r, start + i * step)
        f = "th" if bold else cls
        out.append(f'<text class="{f}" x="{x:.1f}" y="{y:.1f}" text-anchor="middle" '
                   f'dominant-baseline="central" fill="{color}" font-size="{size}">{it}</text>')
    return "\n".join(out)

s = []
s.append('<svg viewBox="0 0 680 545" width="100%" role="img">')
s.append('<title>奇门罗盘同心圆盘面</title>')
s.append('<desc>由外向内：八卦方位、八神、九星、八门、三奇六仪地盘、中宫</desc>')
s.append('''<defs>
<marker id="arrow" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="6" markerHeight="6" orient="auto-start-reverse">
<path d="M2 1L8 5L2 9" fill="none" stroke="context-stroke" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"/>
</marker>
</defs>''')

s.append('<text class="th" x="340" y="24" text-anchor="middle">奇门罗盘 · 同心圆盘面分层模型</text>')
s.append('<text class="ts" x="340" y="42" text-anchor="middle">外圈八卦定方位，向内四层为神盘 / 天盘 / 人盘 / 地盘</text>')

# 同心圆骨架
for r, col, dash in [(200, "#B4B2A9", ""), (172, "#85B7EB", "4 4"), (136, "#5DCAA5", "4 4"),
                     (100, "#EF9F27", "4 4"), (66, "#AFA9EC", "4 4"), (34, "#5F5E5A", "")]:
    d = f' stroke-dasharray="{dash}"' if dash else ""
    s.append(f'<circle cx="{CX}" cy="{CY}" r="{r}" fill="none" stroke="{col}" stroke-width="0.5"{d}/>')

# 外圈：八卦方位 + 洛书数 + 地支
for p in ["巽", "离", "坤", "震", "兑", "艮", "坎", "乾"]:
    a = PAL_ANG[p]
    x, y = pt(186, a)
    i = M["spatial_core"]["palaces"].index(p)
    num = M["spatial_core"]["luoshu_numbers"][i]
    dz = M["spatial_core"]["palace_dizhi"][i]
    dr = M["spatial_core"]["directions"][i]
    s.append(f'<text class="th" x="{x:.1f}" y="{y-7:.1f}" text-anchor="middle" dominant-baseline="central" fill="#444441" font-size="14">{p}·{dr}</text>')
    s.append(f'<text class="ts" x="{x:.1f}" y="{y+10:.1f}" text-anchor="middle" dominant-baseline="central" fill="#5F5E5A" font-size="12">{num} {dz}</text>')

# 八神（神盘）r=154
s.append(ring(154, M["bashen"], -90, 45, "ts", 12, "#0C447C", bold=True))
# 九星（天盘）r=118 —— 九星均布 40°
s.append(ring(118, M["jiuxing"], -90, 40, "ts", 12, "#085041", bold=True))
# 八门（人盘）r=83
s.append(ring(83, M["bamen"], -90, 45, "ts", 12, "#854F0B", bold=True))
# 地盘三奇六仪 r=50
s.append(ring(50, M["sanqi_liuyi"], -90, 40, "ts", 12, "#3C3489", bold=True))
# 中宫
s.append(f'<circle cx="{CX}" cy="{CY}" r="34" fill="#F1EFE8" stroke="#5F5E5A" stroke-width="0.5"/>')
s.append(f'<text class="th" x="{CX}" y="{CY-8:.1f}" text-anchor="middle" dominant-baseline="central" fill="#444441" font-size="14">中宫</text>')
s.append(f'<text class="th" x="{CX}" y="{CY+11:.1f}" text-anchor="middle" dominant-baseline="central" fill="#5F5E5A" font-size="18">5</text>')

# 右侧图例
LX, LY = 468, 70
s.append(f'<rect x="{LX}" y="{LY}" width="192" height="392" rx="12" fill="#F1EFE8" stroke="#5F5E5A" stroke-width="0.5"/>')
s.append(f'<text class="th" x="{LX+16}" y="{LY+26}" dominant-baseline="central" fill="#444441">盘面分层（由外向内）</text>')
legend = [
    ("#B4B2A9", "八卦方位", "九宫 + 洛书数 + 地支"),
    ("#85B7EB", "神盘 · 八神", "值符起旬首宫，阳顺阴逆"),
    ("#5DCAA5", "天盘 · 九星", "天蓬起坎，值符随时干转"),
    ("#EF9F27", "人盘 · 八门", "休门起坎，值使随时旬"),
    ("#AFA9EC", "地盘 · 三奇六仪", "戊己庚辛壬癸丁丙乙"),
    ("#5F5E5A", "中宫 · 5", "寄宫于坤，五行属土"),
]
yy = LY + 52
for col, t1, t2 in legend:
    s.append(f'<circle cx="{LX+24}" cy="{yy}" r="5" fill="none" stroke="{col}" stroke-width="1.5"/>')
    s.append(f'<text class="th" x="{LX+40}" y="{yy-5}" dominant-baseline="central" fill="#444441" font-size="13">{t1}</text>')
    s.append(f'<text class="ts" x="{LX+40}" y="{yy+11}" dominant-baseline="central" fill="#5F5E5A" font-size="12">{t2}</text>')
    yy += 46

s.append(f'<text class="ts" x="{LX+16}" y="{LY+340}" dominant-baseline="central" fill="#5F5E5A" font-size="12">每盘符号位 52 个 = 特征向量维度</text>')
s.append(f'<text class="ts" x="{LX+16}" y="{LY+362}" dominant-baseline="central" fill="#5F5E5A" font-size="12">值符/值使/旬首/空亡由时柱唯一决定</text>')

s.append('<text class="ts" x="340" y="538" text-anchor="middle" fill="#5F5E5A">转盘奇门：地盘不动，天盘九星与三奇六仪随时干旋转；八门、八神各依其序</text>')
s.append('</svg>')

out = r"E:\Projects\HTLB-Platform\tools\_luopan_ring.svg"
open(out, "w", encoding="utf-8").write("\n".join(s))
print("[OK]", out, os.path.getsize(out), "bytes")
print("\n".join(s)[:400])
