import { useEffect, useState } from 'react'
import { cn } from '../lib/utils'

/**
 * 四部经典 · 3D 环列演示动画
 *
 * 视觉对齐项目动画规范（奇门/星座同款语言）：
 *   - 深紫银河星野 + 金色香槟主调
 *   - 中央 3D 古籍卷轴（rotateX 倾斜台面，简册展开 + 金线织边）
 *   - 倾斜椭圆轨道环上四枚金徽章「易 / 道 / 兵 / 策」缓慢公转，
 *     徽章下挂书名副牌，当前选中经典金光高亮
 *   - 四阶段自动循环（卷轴展开 → 徽章入轨 → 篆印点睛 → 文光四射），
 *     进入页面即播放，无需任何手动触发
 *
 * 纯 CSS 3D 实现，零额外依赖。
 */

type Props = {
  /** 当前选中经典的 key（yi/dao/bing/zhe），对应徽章高亮；无则不高亮 */
  activeKey?: string
}

const CLASSICS = [
  { key: 'yi', seal: '易', name: '周易', note: '群经之首' },
  { key: 'dao', seal: '道', name: '道德经', note: '道法自然' },
  { key: 'bing', seal: '兵', name: '孙子兵法', note: '百世兵经' },
  { key: 'zhe', seal: '策', name: '战国策', note: '纵横长短' },
]

const STAGES = [
  '待机 · 简牍尘封中',
  '阶段 I · 卷轴展开 · 简册成列',
  '阶段 II · 四经入环 · 金印就位',
  '阶段 III · 篆印点睛 · 墨韵流光',
  '阶段 IV · 文光四射 · 经义照今',
]

/** 徽章在椭圆轨道上的角度分布（deg），配合 CSS 变量 --a 定位 */
const ANGLES = [0, 90, 180, 270]

const CSS = `
.cl-scene{position:relative;height:430px;overflow:hidden;border-radius:14px;
  background:radial-gradient(130% 100% at 50% 30%,#1a1033 0%,#120b26 40%,#080515 75%,#04030a 100%);
  border:1px solid rgba(251,191,36,.18);perspective:1100px}
.cl-nebula{position:absolute;inset:0;pointer-events:none;
  background:
    radial-gradient(38% 26% at 24% 28%,rgba(147,112,219,.13),transparent 70%),
    radial-gradient(30% 22% at 76% 64%,rgba(186,104,200,.11),transparent 70%),
    radial-gradient(46% 30% at 55% 10%,rgba(94,84,142,.15),transparent 70%)}
.cl-corner{position:absolute;width:18px;height:18px;border-color:rgba(251,211,141,.5);border-style:solid;border-width:0}
/* 星野 */
.cl-stars{position:absolute;inset:0;pointer-events:none}
.cl-stars i{position:absolute;width:2px;height:2px;border-radius:50%;background:#e8d9a0;
  animation:cl-tw 3.4s ease-in-out infinite}
.cl-stars i:nth-child(3n){width:1px;height:1px;opacity:.5}
@keyframes cl-tw{0%,100%{opacity:.25}50%{opacity:.9}}
/* ---- 中央古籍（3D 简册） ---- */
.cl-world{position:absolute;left:50%;top:53%;width:0;height:0;transform-style:preserve-3d;
  transform:rotateX(58deg)}
.cl-book{position:absolute;left:-92px;top:-64px;width:184px;height:128px;transform-style:preserve-3d;
  transition:transform 1.2s cubic-bezier(.22,1,.36,1),opacity 1s ease;
  transform:rotateX(90deg) translateZ(0)}
.stage-1 .cl-book,.stage-2 .cl-book,.stage-3 .cl-book,.stage-4 .cl-book{transform:rotateX(90deg) translateZ(14px)}
/* 册页底板（多层简牍条纹） */
.cl-book-base{position:absolute;inset:0;border-radius:8px;
  background:
    repeating-linear-gradient(0deg,rgba(60,40,16,.9) 0 10px,rgba(48,32,12,.9) 10px 12px),
    linear-gradient(160deg,#4a3115,#2c1c0a);
  border:1px solid rgba(251,211,141,.55);
  box-shadow:0 0 26px rgba(251,191,36,.28),inset 0 0 22px rgba(0,0,0,.55)}
/* 简牍上的竖排经文刻痕 */
.cl-book-lines{position:absolute;inset:8px 12px;opacity:.55;
  background:repeating-linear-gradient(90deg,transparent 0 16px,rgba(251,211,141,.22) 16px 17px)}
/* 封面题签 */
.cl-book-tab{position:absolute;left:50%;top:50%;transform:translate(-50%,-50%) rotateX(0);
  writing-mode:vertical-rl;letter-spacing:.35em;padding:8px 5px;
  font-size:13px;color:#f5e2b8;background:linear-gradient(180deg,#7c1f1f,#5c1414);
  border:1px solid rgba(251,211,141,.65);border-radius:3px;
  box-shadow:0 0 14px rgba(251,191,36,.35);font-family:'Kaiti SC','STKaiti','KaiTi',serif}
/* 书脊金线 + 展开时的光晕 */
.cl-book-spine{position:absolute;left:50%;top:-6px;bottom:-6px;width:2px;transform:translateX(-50%);
  background:linear-gradient(180deg,transparent,#ffd98a,transparent);opacity:.8}
.cl-book-glow{position:absolute;left:50%;top:50%;width:280px;height:200px;transform:translate(-50%,-50%);
  border-radius:50%;background:radial-gradient(closest-side,rgba(251,191,36,.32),transparent);
  opacity:0;transition:opacity 1.2s ease;pointer-events:none}
.stage-3 .cl-book-glow,.stage-4 .cl-book-glow{opacity:1}
.stage-4 .cl-book-glow{background:radial-gradient(closest-side,rgba(251,191,36,.5),transparent)}
/* ---- 轨道环与四经徽章 ---- */
.cl-orbit{position:absolute;left:50%;top:50%;width:0;height:0;transform-style:preserve-3d}
.cl-orbit-ring{position:absolute;left:50%;top:50%;width:318px;height:318px;margin:-159px 0 0 -159px;
  border-radius:50%;border:1px dashed rgba(251,211,141,.35);
  box-shadow:0 0 30px rgba(251,191,36,.08) inset}
.cl-orbit-ring2{position:absolute;left:50%;top:50%;width:384px;height:384px;margin:-192px 0 0 -192px;
  border-radius:50%;border:1px dotted rgba(148,120,200,.28)}
.cl-spin{position:absolute;left:0;top:0;transform-style:preserve-3d;
  animation:cl-rot 46s linear infinite}
@keyframes cl-rot{from{transform:rotateZ(0)}to{transform:rotateZ(360deg)}}
/* 反向自旋层：与公转同周期抵消，保证徽章字面永远朝前 */
.cl-counter{position:absolute;left:0;top:0;transform-style:preserve-3d;
  animation:cl-rot-rev 46s linear infinite}
@keyframes cl-rot-rev{from{transform:rotateZ(0)}to{transform:rotateZ(-360deg)}}
.cl-badge-wrap{position:absolute;left:0;top:0;transform-style:preserve-3d}
/* 徽章本体：抵消自身静态角度并立起朝向观众 */
.cl-badge{position:absolute;left:-26px;top:-26px;width:52px;height:52px;border-radius:50%;
  display:flex;align-items:center;justify-content:center;
  background:radial-gradient(circle at 34% 28%,#fdf0cf,#e7c565 46%,#9c7a2c);
  border:1.5px solid rgba(120,84,20,.8);
  box-shadow:0 0 16px rgba(251,191,36,.45),inset 0 -6px 12px rgba(90,60,10,.5);
  font-size:22px;font-weight:700;color:#4a2f08;
  font-family:'Kaiti SC','STKaiti','KaiTi',serif;
  transform:rotateZ(calc(var(--a) * -1deg)) rotateX(-58deg);
  transition:box-shadow .6s ease,filter .6s ease}
.cl-tag{position:absolute;left:50%;top:32px;transform:translate(-50%,0) rotateZ(calc(var(--a) * -1deg)) rotateX(-58deg);
  white-space:nowrap;font-size:10px;letter-spacing:.12em;color:#e6cf9a;
  text-shadow:0 0 8px rgba(251,191,36,.5);opacity:.85}
.cl-badge-wrap.active .cl-badge{
  box-shadow:0 0 30px rgba(253,224,124,.95),0 0 60px rgba(251,191,36,.5),inset 0 -6px 12px rgba(90,60,10,.5);
  filter:brightness(1.18);color:#2c1a04}
.cl-badge-wrap.active .cl-tag{color:#ffe9ad;opacity:1}
/* 徽章脚下的光点（沿轨线） */
.cl-dot{position:absolute;left:-3px;top:-3px;width:6px;height:6px;border-radius:50%;
  background:#ffe6a6;box-shadow:0 0 10px rgba(251,191,36,.9)}
/* 阶段可见性（入场编排） */
.cl-fade{opacity:0;transition:opacity 1s ease}
.stage-1 .cl-fade,.stage-2 .cl-fade,.stage-3 .cl-fade,.stage-4 .cl-fade{opacity:1}
.cl-fade-late{opacity:0;transition:opacity 1s ease .2s}
.stage-2 .cl-fade-late,.stage-3 .cl-fade-late,.stage-4 .cl-fade-late{opacity:1}
/* 顶栏标题 */
.cl-title{position:absolute;left:0;right:0;top:14px;text-align:center;pointer-events:none;
  font-size:15px;letter-spacing:.5em;text-indent:.5em;
  background:linear-gradient(90deg,#c9a86a,#f7e7bd 45%,#c9a86a);
  -webkit-background-clip:text;background-clip:text;color:transparent;
  font-family:'Kaiti SC','STKaiti','KaiTi',serif}
.cl-sub{position:absolute;left:0;right:0;top:40px;text-align:center;pointer-events:none;
  font-size:10px;letter-spacing:.3em;color:rgba(230,207,154,.55)}
/* 左下图例 */
.cl-legend{position:absolute;left:14px;bottom:12px;display:flex;flex-direction:column;gap:3px;
  font-size:10px;color:rgba(230,207,154,.75);pointer-events:none}
.cl-legend b{color:#f0dcab;font-weight:600}
/* 底部阶段文案 */
.cl-stagebar{position:absolute;left:50%;bottom:12px;transform:translateX(-50%);
  display:flex;align-items:center;gap:8px;padding:5px 12px;border-radius:999px;
  background:rgba(20,12,40,.72);border:1px solid rgba(251,211,141,.25);backdrop-filter:blur(4px)}
.cl-stagebar .pulse{width:7px;height:7px;border-radius:50%;background:#ffd98a;
  box-shadow:0 0 8px rgba(251,191,36,.9);animation:cl-pulse 1.6s ease-in-out infinite}
@keyframes cl-pulse{0%,100%{opacity:.35;transform:scale(.85)}50%{opacity:1;transform:scale(1.15)}}
.cl-stagebar span{font-size:11px;letter-spacing:.12em;color:#f0dcab}
/* 文光四射（阶段 IV） */
.cl-rays{position:absolute;left:50%;top:53%;width:0;height:0;pointer-events:none;opacity:0;
  transition:opacity 1s ease}
.stage-4 .cl-rays{opacity:1}
.cl-rays i{position:absolute;left:-1px;top:-150px;width:2px;height:150px;
  transform-origin:50% 150px;
  background:linear-gradient(180deg,transparent,rgba(253,230,166,.85));
  animation:cl-ray 2.4s ease-in-out infinite}
@keyframes cl-ray{0%,100%{opacity:.15}50%{opacity:.85}}
@media (prefers-reduced-motion:reduce){
  .cl-spin{animation:none}
  .cl-stars i{animation:none;opacity:.5}
  .cl-rays i{animation:none;opacity:.4}
  .cl-stagebar .pulse{animation:none}
}
`

export default function ClassicsAnim({ activeKey }: Props) {
  const [stage, setStage] = useState(0)

  // 四阶段自动循环（0 待机短暂停留后进入 1-4）
  useEffect(() => {
    const DUR = [1600, 3400, 3400, 3400, 4200]
    let t: number
    let stop = false
    const tick = (i: number) => {
      if (stop) return
      setStage(i)
      t = window.setTimeout(() => tick((i + 1) % DUR.length), DUR[i])
    }
    tick(0)
    return () => {
      stop = true
      window.clearTimeout(t)
    }
  }, [])

  return (
    <div className={cn('cl-scene mb-5', `stage-${stage}`)} aria-label="四部经典 3D 环列演示">
      <style>{CSS}</style>
      <div className="cl-nebula" />
      <div className="cl-stars">
        {Array.from({ length: 42 }).map((_, i) => (
          <i
            key={i}
            style={{
              left: `${(i * 37) % 100}%`,
              top: `${(i * 53) % 92}%`,
              animationDelay: `${(i % 9) * 0.4}s`,
            }}
          />
        ))}
      </div>
      <span className="cl-corner" style={{ left: 10, top: 10, borderLeftWidth: 1.5, borderTopWidth: 1.5 }} />
      <span className="cl-corner" style={{ right: 10, top: 10, borderRightWidth: 1.5, borderTopWidth: 1.5 }} />
      <span className="cl-corner" style={{ left: 10, bottom: 10, borderLeftWidth: 1.5, borderBottomWidth: 1.5 }} />
      <span className="cl-corner" style={{ right: 10, bottom: 10, borderRightWidth: 1.5, borderBottomWidth: 1.5 }} />

      <div className="cl-title">四库经环</div>
      <div className="cl-sub">易 · 道 · 兵 · 策</div>

      <div className="cl-world">
        {/* 轨道环（倾斜盘面内） */}
        <div className="cl-orbit cl-fade">
          <div className="cl-orbit-ring" />
        </div>
        <div className="cl-orbit cl-fade-late">
          <div className="cl-orbit-ring2" />
        </div>

        {/* 四经徽章：沿轨道公转，反向层抵消旋转保持字面朝前 */}
        <div className="cl-orbit cl-fade-late">
          <div className="cl-spin">
            {CLASSICS.map((c, i) => (
              <div
                key={c.key}
                className={cn('cl-badge-wrap', activeKey === c.key && 'active')}
                style={{ transform: `rotateZ(${ANGLES[i]}deg) translateX(159px)`, ['--a' as string]: ANGLES[i] }}
              >
                <div className="cl-counter">
                  <span className="cl-dot" />
                  <div className="cl-badge">{c.seal}</div>
                  <div className="cl-tag">
                    {c.name} · {c.note}
                  </div>
                </div>
              </div>
            ))}
          </div>
        </div>

        {/* 中央古籍 */}
        <div className="cl-book">
          <div className="cl-book-base" />
          <div className="cl-book-lines" />
          <div className="cl-book-spine" />
          <div className="cl-book-tab">四库全书</div>
        </div>
        <div className="cl-book-glow" />

        {/* 阶段 IV 文光四射 */}
        <div className="cl-rays">
          {Array.from({ length: 12 }).map((_, i) => (
            <i key={i} style={{ transform: `rotateZ(${i * 30}deg)`, animationDelay: `${(i % 4) * 0.3}s` }} />
          ))}
        </div>
      </div>

      <div className="cl-legend">
        <span>
          <b>周易</b> 六十四卦经传 · 十翼
        </span>
        <span>
          <b>道德经</b> 王弼本八十一章
        </span>
        <span>
          <b>孙子兵法</b> 十三篇
        </span>
        <span>
          <b>战国策</b> 三十三卷四百九十八篇
        </span>
      </div>

      <div className="cl-stagebar">
        <span className="pulse" />
        <span>{STAGES[stage]}</span>
      </div>
    </div>
  )
}
