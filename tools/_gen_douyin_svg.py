# -*- coding: utf-8 -*-
"""生成「抖音罗盘」6 环结构 SVG。
源码：E:\\Projects\\Html-Example\\抖音罗盘\\js\\demo.js
核心模型：
  6 环汉字数字标签（月12/日31/星期7/时24/分60/秒60 = 194 个）
  半径公式 r = (i+1)*35 + 50*i
  角度公式 deg = 360/count * (j - nowValue)  → 当前值恒指向正上方
  标签 rotate(-90+deg) → 文字沿半径切向
  当前值标红；2 秒后整体 rotate(90deg) 并切到圆模式
"""
import math

CX, CY = 245, 262
SCALE = 200 / 460.0

RINGS = [
    ("月",   12, ["壹月", "贰月", "叁月", "肆月", "伍月", "陆月", "柒月", "捌月", "玖月", "拾月", "拾壹月", "拾贰月"], "#EEEDFE", "#534AB7", "#3C3489"),
    ("日",   31, ["壹号", "拾号", "贰拾号", "叁拾壹号"], "#FAECE7", "#993C1D", "#712B13"),
    ("星期",  7, ["星期日", "星期壹", "星期贰", "星期叁", "星期肆", "星期伍", "星期陆"], "#E1F5EE", "#0F6E56", "#085041"),
    ("时",   24, ["零点", "陆点", "拾贰点", "贰拾叁点"], "#E6F1FB", "#185FA5", "#0C447C"),
    ("分",   60, ["壹分", "拾伍分", "叁拾分", "肆拾伍分", "陆拾分"], "#FAEEDA", "#854F0B", "#633806"),
    ("秒",   60, ["壹秒", "拾伍秒", "叁拾秒", "肆拾伍秒", "陆拾秒"], "#FBEAF0", "#993556", "#72243E"),
]

s = []
s.append('<svg viewBox="0 0 680 520" width="100%" role="img">')
s.append('<title>抖音罗盘六环结构模型</title>')
s.append('<desc>六圈同心圆汉字数字标签，每圈独立旋转使当前时间值指向正上方，当前值标红</desc>')
s.append('''<defs>
<marker id="arrow" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="6" markerHeight="6" orient="auto-start-reverse">
<path d="M2 1L8 5L2 9" fill="none" stroke="context-stroke" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"/>
</marker>
</defs>''')
s.append('<text class="th" x="340" y="24" text-anchor="middle">抖音罗盘 · 六环结构模型</text>')
s.append('<text class="ts" x="340" y="42" text-anchor="middle">Html-Example/抖音罗盘 · 194 个汉字数字标签 · 每环独立旋转对齐当前值</text>')

# 六环圆
for i, (name, cnt, samples, fill, stroke, txt) in enumerate(RINGS):
    r_raw = (i + 1) * 35 + 50 * i
    r = r_raw * SCALE
    s.append(f'<circle cx="{CX}" cy="{CY}" r="{r:.1f}" fill="none" stroke="{stroke}" stroke-width="0.5" stroke-dasharray="4 4"/>')

# 每环顶部放「当前值」示例（演示对齐规则）
for i, (name, cnt, samples, fill, stroke, txt) in enumerate(RINGS):
    r_raw = (i + 1) * 35 + 50 * i
    r = r_raw * SCALE
    x, y = CX, CY - r
    s.append(f'<circle cx="{x}" cy="{y}" r="3" fill="{stroke}"/>')
    s.append(f'<text class="th" x="{x}" y="{y-12:.1f}" text-anchor="middle" dominant-baseline="central" fill="{txt}" font-size="12">{samples[0]}</text>')

# 中心
s.append(f'<circle cx="{CX}" cy="{CY}" r="{35*SCALE*0.55:.1f}" fill="#F1EFE8" stroke="#5F5E5A" stroke-width="0.5"/>')
s.append(f'<text class="ts" x="{CX}" y="{CY}" text-anchor="middle" dominant-baseline="central" fill="#5F5E5A" font-size="11">clock</text>')

# 从中心到最外环的对齐箭头（当前值→正上方）
s.append(f'<line x1="{CX}" y1="{CY}" x2="{CX}" y2="{CY-200:.1f}" stroke="#A32D2D" stroke-width="1.5" marker-end="url(#arrow)"/>')
s.append(f'<text class="ts" x="{CX+8}" y="{CY-108:.1f}" dominant-baseline="central" fill="#A32D2D" font-size="12">当前值对齐线</text>')
s.append(f'<text class="ts" x="{CX+8}" y="{CY-90:.1f}" dominant-baseline="central" fill="#A32D2D" font-size="11">deg = 360/n × (j − now)</text>')

# 右侧数据表
LX, LY = 452, 66
s.append(f'<rect x="{LX}" y="{LY}" width="196" height="300" rx="12" fill="#F1EFE8" stroke="#5F5E5A" stroke-width="0.5"/>')
s.append(f'<text class="th" x="{LX+14}" y="{LY+24}" dominant-baseline="central" fill="#444441">六环参数（源码实测）</text>')
yy = LY + 50
for i, (name, cnt, samples, fill, stroke, txt) in enumerate(RINGS):
    r_raw = (i + 1) * 35 + 50 * i
    s.append(f'<circle cx="{LX+22}" cy="{yy}" r="4.5" fill="none" stroke="{stroke}" stroke-width="1.5"/>')
    s.append(f'<text class="th" x="{LX+34}" y="{yy-5}" dominant-baseline="central" fill="#444441" font-size="13">{name}环 · {cnt} 项</text>')
    s.append(f'<text class="ts" x="{LX+34}" y="{yy+11}" dominant-baseline="central" fill="#5F5E5A" font-size="11">r = {(i+1)*35} + 50×{i} = {r_raw}px</text>')
    yy += 40

s.append(f'<text class="ts" x="{LX+14}" y="{LY+296}" dominant-baseline="central" fill="#5F5E5A" font-size="11">标签总数 12+31+7+24+60+60 = 194</text>')

# 底部机制说明
s.append('<rect x="40" y="386" width="608" height="104" rx="12" fill="#FCEBEB" stroke="#A32D2D" stroke-width="0.5"/>')
s.append('<text class="th" x="56" y="410" dominant-baseline="central" fill="#791F1F">运行机制（runTime，每 100ms）</text>')
s.append('<text class="ts" x="56" y="434" dominant-baseline="central" fill="#A32D2D" font-size="12">① init() 建 194 个 div.label，textSet 按 [月,日,星期,时,分,秒] 六组索引</text>')
s.append('<text class="ts" x="56" y="454" dominant-baseline="central" fill="#A32D2D" font-size="12">② 取当前值 nowValue，对应标签 style.color = red，其余复位白色</text>')
s.append('<text class="ts" x="56" y="474" dominant-baseline="central" fill="#A32D2D" font-size="12">③ x = r·sin(deg)+w/2，y = h/2−r·cos(deg)；标签 rotate(−90+deg) 切向排布</text>')
s.append('<text class="ts" x="56" y="494" dominant-baseline="central" fill="#A32D2D" font-size="12">④ 2 秒后 changeCircle()：isCircle=true 且整体 rotate(90deg)</text>')

s.append('</svg>')

out = r"E:\Projects\HTLB-Platform\tools\_douyin_luopan.svg"
open(out, "w", encoding="utf-8").write("\n".join(s))
print("[OK]", out)
print("环半径(原始):", [(n, (i+1)*35+50*i) for i, (n, c, sm, f, st, t) in enumerate(RINGS)])
