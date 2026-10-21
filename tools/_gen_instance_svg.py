# -*- coding: utf-8 -*-
"""把 qimen_instance.json 渲染成 App 同款 3×3 奇门盘 SVG。"""
import json, os

R = json.load(open(r"E:\Projects\HTLB-Platform\datasets\normalized\qimen_instance.json",
                   encoding="utf-8"))
GW = R["gongwei"]                       # [4,9,2,3,5,7,8,1,6]
NAME = R["gong_name"]
PINYIN = {"巽": "XUN", "离": "LI", "坤": "KUN", "震": "ZHEN", "中": "ZHONG",
          "兑": "DUI", "艮": "GEN", "坎": "KAN", "乾": "QIAN"}
WX = {"巽": ("木", "#E1F5EE", "#0F6E56", "#085041"), "离": ("火", "#FAECE7", "#993C1D", "#712B13"),
      "坤": ("土", "#FAEEDA", "#854F0B", "#633806"), "震": ("木", "#E1F5EE", "#0F6E56", "#085041"),
      "中": ("土", "#F1EFE8", "#5F5E5A", "#444441"), "兑": ("金", "#E6F1FB", "#185FA5", "#0C447C"),
      "艮": ("土", "#FAEEDA", "#854F0B", "#633806"), "坎": ("水", "#E6F1FB", "#185FA5", "#0C447C"),
      "乾": ("金", "#E6F1FB", "#185FA5", "#0C447C")}
DIZHI = ["辰巳", "午", "未申", "卯", "", "酉", "丑寅", "子", "亥戌"]

CW, CH, GX, GY = 200, 132, 40, 168
s = []
s.append('<svg viewBox="0 0 680 645" width="100%" role="img">')
s.append('<title>奇门遁甲排盘实例</title>')
s.append('<desc>按 MartingKing/AAAI 源码复现的奇门盘，含八神、八门、九星、天盘干、地盘干</desc>')
s.append('''<defs>
<marker id="arrow" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="6" markerHeight="6" orient="auto-start-reverse">
<path d="M2 1L8 5L2 9" fill="none" stroke="context-stroke" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"/>
</marker>
</defs>''')
s.append('<text class="th" x="340" y="24" text-anchor="middle">奇门遁甲排盘 · 模型实例化</text>')
s.append(f'<text class="ts" x="340" y="42" text-anchor="middle">{R["datetime"]}　四柱 {" ".join(R["sizhu"])}</text>')

# 顶部信息条
s.append(f'<rect x="40" y="56" width="600" height="96" rx="12" fill="#F1EFE8" stroke="#5F5E5A" stroke-width="0.5"/>')
s.append(f'<text class="th" x="56" y="80" dominant-baseline="central" fill="#712B13" font-size="15">{R["dun"]}</text>')
s.append(f'<text class="ts" x="56" y="104" dominant-baseline="central" fill="#5F5E5A" font-size="12">节气 {R["jieqi"]} · {R["yuan"]}</text>')
s.append(f'<text class="ts" x="56" y="126" dominant-baseline="central" fill="#5F5E5A" font-size="12">由 1:1 移植 AAAI 源码算出</text>')
info = [("旬首", R["xunshou"]), ("值符", R["zhifu"]), ("值使", R["zhishi"]),
        ("时柱", R["sizhu"][3]), ("日柱", R["sizhu"][2])]
xx = 250
for k, v in info:
    s.append(f'<text class="th" x="{xx}" y="86" dominant-baseline="central" fill="#444441" font-size="13">{k}：{v}</text>')
    xx += 78
s.append(f'<text class="ts" x="250" y="118" dominant-baseline="central" fill="#5F5E5A" font-size="12">地盘不动 · 天盘九星与三奇六仪随时干旋转</text>')
s.append(f'<text class="ts" x="250" y="138" dominant-baseline="central" fill="#5F5E5A" font-size="12">八神值符起旬首宫 · 八门值使随时旬</text>')

# 九宫格
for idx, gw in enumerate(GW):
    col, row = idx % 3, idx // 3
    x = GX + col * CW
    y = GY + row * CH
    nm = NAME[str(gw)]
    wx, fill, stroke, txt = WX[nm]
    s.append(f'<rect x="{x}" y="{y}" width="{CW-4}" height="{CH-4}" rx="10" fill="{fill}" stroke="{stroke}" stroke-width="0.5"/>')
    # 宫名行：洛书数 + 宫名 + 拼音
    s.append(f'<text class="th" x="{x+14}" y="{y+20}" dominant-baseline="central" fill="{txt}" font-size="15">{gw} {nm}</text>')
    s.append(f'<text class="ts" x="{x+CW-18}" y="{y+20}" text-anchor="end" dominant-baseline="central" fill="{txt}" font-size="11">{PINYIN[nm]}</text>')
    if gw != 5:
        # 八神
        s.append(f'<text class="ts" x="{x+14}" y="{y+44}" dominant-baseline="central" fill="#0C447C" font-size="12">{R["bashen"][idx]}</text>')
        # 八门 + 天盘干
        s.append(f'<text class="th" x="{x+14}" y="{y+70}" dominant-baseline="central" fill="#854F0B" font-size="13">{R["bamen"][idx]}</text>')
        s.append(f'<text class="th" x="{x+CW-18}" y="{y+70}" text-anchor="end" dominant-baseline="central" fill="#854F0B" font-size="13">{R["tianpangan"][idx]}</text>')
        # 九星 + 地盘干
        s.append(f'<text class="th" x="{x+14}" y="{y+98}" dominant-baseline="central" fill="#085041" font-size="13">{R["jiuxing"][idx]}</text>')
        s.append(f'<text class="th" x="{x+CW-18}" y="{y+98}" text-anchor="end" dominant-baseline="central" fill="#3C3489" font-size="13">{R["dipangan"][idx]}</text>')
        # 五行/地支
        s.append(f'<text class="ts" x="{x+14}" y="{y+120}" dominant-baseline="central" fill="{txt}" font-size="11">{wx} {DIZHI[idx]}</text>')
    else:
        s.append(f'<text class="th" x="{x+CW/2-2}" y="{y+62}" text-anchor="middle" dominant-baseline="central" fill="#444441" font-size="16">中宫</text>')
        s.append(f'<text class="ts" x="{x+CW/2-2}" y="{y+88}" text-anchor="middle" dominant-baseline="central" fill="#5F5E5A" font-size="12">寄坤二宫 · 天禽</text>')

# 图例
LY = GY + 3 * CH + 12
s.append(f'<rect x="40" y="{LY}" width="600" height="52" rx="12" fill="#F1EFE8" stroke="#5F5E5A" stroke-width="0.5"/>')
leg = [("#0C447C", "蓝字=八神"), ("#854F0B", "棕字=八门/天盘干"), ("#085041", "绿字=九星"), ("#3C3489", "紫字=地盘干")]
lx = 60
for c, t in leg:
    s.append(f'<rect x="{lx}" y="{LY+18}" width="10" height="10" rx="2" fill="{c}"/>')
    s.append(f'<text class="ts" x="{lx+16}" y="{LY+24}" dominant-baseline="central" fill="#5F5E5A" font-size="12">{t}</text>')
    lx += 150
s.append('</svg>')

out = r"E:\Projects\HTLB-Platform\tools\_qimen_instance.svg"
open(out, "w", encoding="utf-8").write("\n".join(s))
print("[OK]", out, os.path.getsize(out), "bytes")
