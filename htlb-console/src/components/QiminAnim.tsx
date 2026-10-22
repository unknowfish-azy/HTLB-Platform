import { useEffect, useMemo, useRef, useState } from 'react'

/**
 * 齐民要术 · 知识库 3D 演示动画
 *
 * 视觉语言（对齐小红书同类热门内容的呈现风格）：
 *   - 深紫银河星野 + 金色香槟主调
 *   - 中央金印「齐民要术」（2×2 印文，阶段 IV 点亮脉冲）
 *   - 倾斜椭圆轨道盘（PITCH 64°）：五谷 glyph（禾麦稻黍菽）金点入轨公转
 *   - 八枚竹简立于盘后（安身防病省钱维权），逐枚列阵展开
 *   - 顶部金色渐变标题 + 阶段字幕，左下数据图例
 *
 * 自动播放：进入页面即从阶段 I 开始循环，纯 CSS 3D 演绎，零额外依赖。
 */

const GRAINS = [
  { glyph: '禾', name: '禾', r: 96, period: 13 },
  { glyph: '麦', name: '麦', r: 124, period: 19 },
  { glyph: '稻', name: '稻', r: 150, period: 27 },
  { glyph: '黍', name: '黍', r: 174, period: 37 },
  { glyph: '菽', name: '菽', r: 196, period: 49 },
]

/** 八枚竹简：字 + 横向排布位置（px）+ 展开扇角（deg） */
const SLIPS = [
  { ch: '安', x: -138, fan: -14 },
  { ch: '身', x: -98, fan: -10 },
  { ch: '防', x: -58, fan: -6 },
  { ch: '病', x: -20, fan: -2 },
  { ch: '省', x: 20, fan: 2 },
  { ch: '钱', x: 58, fan: 6 },
  { ch: '维', x: 98, fan: 10 },
  { ch: '权', x: 138, fan: 14 },
]

const SEAL_CHARS = ['齐', '民', '要', '术']

const STAGES = [
  '待机 · 简牍唤醒中',
  '阶段 I · 银河展开 · 书匣浮现',
  '阶段 II · 竹简列阵 · 经世条目',
  '阶段 III · 五谷入环 · 各安其位',
  '阶段 IV · 金印归位 · 千年要术点亮',
]

const CSS = `
.qa3d-scene{position:relative;height:440px;overflow:hidden;border-radius:14px;
  background:radial-gradient(130% 100% at 50% 30%,#1a1033 0%,#120b26 40%,#080515 75%,#04030a 100%);
  border:1px solid rgba(251,191,36,.18);perspective:1100px}
.qa3d-nebula{position:absolute;inset:0;pointer-events:none;
  background:
    radial-gradient(38% 26% at 24% 28%,rgba(147,112,219,.14),transparent 70%),
    radial-gradient(30% 22% at 76% 62%,rgba(186,104,200,.12),transparent 70%),
    radial-gradient(46% 30% at 55% 12%,rgba(94,84,142,.16),transparent 70%)}
.qa3d-corner{position:absolute;width:18px;height:18px;border-color:rgba(251,211,141,.5);border-style:solid;border-width:0}
.qa3d-world{position:absolute;left:50%;top:58%;width:0;height:0;transform-style:preserve-3d;
  transform:rotateX(64deg)}
.qa3d-circle{position:absolute;border-radius:9999px;left:0;top:0}
.qa3d-orbitdot{position:absolute;left:0;top:0;transform-style:preserve-3d}
.qa3d-grain{position:absolute;width:26px;height:26px;margin:-13px 0 0 -13px;border-radius:9999px;
  display:flex;align-items:center;justify-content:center;font-size:13px;color:#fde68a;
  background:radial-gradient(circle at 40% 35%,#fef3c7 0%,#fbbf24 55%,#92610e 100%);
  box-shadow:0 0 14px 3px rgba(251,191,36,.5);transform:rotateX(-64deg)}
.qa3d-slipwrap{position:absolute;left:0;top:0;transform-style:preserve-3d;transform-origin:center bottom}
.qa3d-slip{width:22px;height:112px;margin-left:-11px;border-radius:3px;position:relative;
  transform-origin:center bottom;transition:transform 1.2s cubic-bezier(.22,1,.36,1),opacity 1s ease;
  background:linear-gradient(to bottom,#2a1c0e 0%,#4a3418 45%,#241708 100%);
  border:1px solid rgba(251,211,141,.45);
  box-shadow:0 0 10px rgba(251,191,36,.22),inset 0 0 6px rgba(0,0,0,.6);
  display:flex;align-items:center;justify-content:center}
.qa3d-slip::before,.qa3d-slip::after{content:'';position:absolute;left:3px;right:3px;height:1px;
  background:rgba(251,211,141,.4)}
.qa3d-slip::before{top:8px}
.qa3d-slip::after{bottom:8px}
.qa3d-slip span{font-size:15px;font-weight:600;color:#fde68a;text-shadow:0 0 8px rgba(251,191,36,.55)}
.qa3d-seal{position:absolute;left:0;top:0;width:104px;height:104px;margin:-52px 0 0 -52px;
  transform:rotateX(-64deg);border-radius:10px;display:grid;grid-template-columns:1fr 1fr;
  place-items:center;padding:10px;gap:2px;
  background:linear-gradient(145deg,rgba(60,38,12,.92),rgba(30,18,6,.94));
  border:2px solid rgba(251,191,36,.55);
  box-shadow:0 0 18px rgba(251,191,36,.3),inset 0 0 14px rgba(251,191,36,.12);
  transition:box-shadow 1.2s ease,opacity 1s ease}
.qa3d-seal span{font-size:30px;font-weight:700;line-height:1;
  background:linear-gradient(180deg,#fef3c7,#fbbf24);-webkit-background-clip:text;background-clip:text;
  color:transparent;text-shadow:0 0 14px rgba(251,191,36,.35)}
.qa3d-title{position:absolute;left:0;right:0;top:9px;text-align:center;font-size:8px;letter-spacing:.34em;
  color:rgba(253,230,138,.7);z-index:5}
.qa3d-title-main{position:absolute;left:0;right:0;top:21px;text-align:center;font-size:15px;font-weight:700;
  letter-spacing:.3em;background:linear-gradient(90deg,#fde68a 0%,#fbbf24 50%,#fde68a 100%);
  -webkit-background-clip:text;background-clip:text;color:transparent;
  text-shadow:0 0 22px rgba(251,191,36,.25);z-index:5}
.qa3d-cap{position:absolute;left:0;right:0;top:46px;text-align:center;font-size:11px;letter-spacing:.18em;
  color:#e8d49a;text-shadow:0 0 12px rgba(251,191,36,.5);z-index:5;animation:qa3d-fade .5s ease}
.qa3d-legend{position:absolute;left:36px;bottom:22px;font-size:9px;letter-spacing:.14em;
  color:rgba(253,230,138,.55);z-index:5}
.qa3d-mono{font-family:ui-monospace,SFMono-Regular,Menlo,monospace}
.qa3d-star{position:absolute;border-radius:9999px;background:#fef3c7;animation:qa3d-twinkle 4s ease-in-out infinite}
.qa3d-gold{animation:qa3d-gold 1.7s ease-in-out infinite}
.qa3d-grainwrap{transform-style:preserve-3d;animation:qa3d-spin linear infinite}
@keyframes qa3d-spin{to{transform:rotate(360deg)}}
@keyframes qa3d-pulse{0%,100%{box-shadow:0 0 18px rgba(251,191,36,.3),inset 0 0 14px rgba(251,191,36,.12)}
  50%{box-shadow:0 0 42px 10px rgba(252,211,77,.55),inset 0 0 22px rgba(252,211,77,.25)}}
@keyframes qa3d-twinkle{0%,100%{opacity:.15}50%{opacity:.8}}
@keyframes qa3d-gold{0%,100%{box-shadow:0 0 6px 1px rgba(251,191,36,.5)}50%{box-shadow:0 0 22px 7px rgba(251,191,36,.95)}}
@keyframes qa3d-fade{from{opacity:0;transform:translateY(-4px)}to{opacity:1;transform:none}}
@media (prefers-reduced-motion:reduce){.qa3d-star{animation:none}.qa3d-seal{animation:none}.qa3d-grainwrap{animation:none}}
@media (max-width:640px){.qa3d-scene{height:360px}.qa3d-world{transform:rotateX(64deg) scale(.68)}
  .qa3d-title-main{font-size:12px;letter-spacing:.18em}}
`

export default function QiminAnim() {
  const [stage, setStage] = useState(0)
  const timer = useRef<ReturnType<typeof setTimeout> | null>(null)

  // 自动播放 + 循环（各阶段停留肉眼可辨）
  useEffect(() => {
    if (stage >= 1 && stage < 4) {
      const dwell = stage === 1 ? 3000 : stage === 2 ? 2800 : 2800
      timer.current = setTimeout(() => setStage((s) => s + 1), dwell)
    } else if (stage === 4) {
      timer.current = setTimeout(() => setStage(1), 6400)
    }
    return () => {
      if (timer.current) clearTimeout(timer.current)
    }
  }, [stage])

  useEffect(() => {
    const t = setTimeout(() => setStage(1), 400)
    return () => clearTimeout(t)
  }, [])

  const stars = useMemo(
    () =>
      Array.from({ length: 34 }, (_, i) => ({
        left: `${(i * 97 + 23) % 100}%`,
        top: `${(i * 61 + 7) % 100}%`,
        size: i % 6 === 0 ? 2 : 1,
        delay: `${(i % 8) * 0.4}s`,
      })),
    [],
  )

  const show = (minStage: number) => (stage >= minStage ? 1 : 0)

  return (
    <div className="mb-5">
      <style>{CSS}</style>

      <div className="qa3d-scene" role="img" aria-label="齐民要术知识库 3D 演示">
        {/* 银河星云 */}
        <div className="qa3d-nebula" />
        {/* 角标 HUD */}
        <span className="qa3d-corner" style={{ left: 10, top: 10, borderLeftWidth: 1, borderTopWidth: 1 }} />
        <span className="qa3d-corner" style={{ right: 10, top: 10, borderRightWidth: 1, borderTopWidth: 1 }} />
        <span className="qa3d-corner" style={{ left: 10, bottom: 10, borderLeftWidth: 1, borderBottomWidth: 1 }} />
        <span className="qa3d-corner" style={{ right: 10, bottom: 10, borderRightWidth: 1, borderBottomWidth: 1 }} />
        <AzmHud />

        {/* 星空 */}
        {stars.map((s, i) => (
          <span key={i} className="qa3d-star" style={{ left: s.left, top: s.top, width: s.size, height: s.size, animationDelay: s.delay }} />
        ))}

        {/* 标题层 */}
        <div className="qa3d-title qa3d-mono">COMPENDIUM OF LIVING · SEVEN CENTURIES OF PRACTICAL WISDOM</div>
        <div className="qa3d-title-main">齐民要术 · 千年生存指南</div>
        <div className="qa3d-cap qa3d-mono" key={stage}>
          <span className="text-amber-300">◆</span> {STAGES[stage]} <span className="text-amber-300">◆</span>
        </div>

        {/* 左下数据图例 */}
        <div className="qa3d-legend qa3d-mono">765 条 · 34 节 · 证据分级 A / B / C</div>

        {/* 3D 世界 */}
        <div className="qa3d-world">
          {/* 同心虚线轨道 */}
          {[96, 150, 196].map((r) => (
            <div
              key={r}
              className="qa3d-circle"
              style={{
                left: -r,
                top: -r,
                width: r * 2,
                height: r * 2,
                border: '1px dashed rgba(251,211,141,.22)',
                opacity: stage >= 3 ? 1 : 0,
                transition: 'opacity 1s',
              }}
            />
          ))}

          {/* 五谷金点公转：常驻 + opacity 显隐，纯 CSS 动画（GPU 合成），循环时位置连续 */}
          {GRAINS.map((g, i) => (
            <div
              key={g.glyph}
              className="qa3d-orbitdot"
              style={{ opacity: stage >= 3 ? 1 : 0, transition: 'opacity 1s' }}
            >
              <div
                className="qa3d-grainwrap"
                style={{
                  animationDuration: `${g.period}s`,
                  animationDelay: `${-((i * 72) / 360) * g.period}s`,
                }}
              >
                <div style={{ transform: `translateX(${g.r}px)`, transformStyle: 'preserve-3d' }}>
                  <div className="qa3d-grain">{g.glyph}</div>
                </div>
              </div>
            </div>
          ))}

          {/* 八枚竹简（立于盘后，阶段 II 逐枚列阵） */}
          {SLIPS.map((s, i) => (
            <div key={s.ch} className="qa3d-slipwrap" style={{ transform: `translateX(${s.x}px) translateY(-46px)` }}>
              <div
                className="qa3d-slip"
                style={{
                  transform: `rotateX(-64deg) rotateY(${s.fan}deg)`,
                  opacity: show(2),
                  transitionDelay: `${i * 0.12}s`,
                }}
              >
                <span>{s.ch}</span>
              </div>
            </div>
          ))}

          {/* 中央金印（阶段 IV 点亮） */}
          <div
            className="qa3d-seal"
            style={{
              opacity: stage >= 1 ? 1 : 0.25,
              animation: stage >= 4 ? 'qa3d-pulse 2.6s ease-in-out infinite' : 'none',
            }}
          >
            {SEAL_CHARS.map((c) => (
              <span key={c}>{c}</span>
            ))}
          </div>
        </div>
      </div>
    </div>
  )
}

/** 方位角 HUD：独立小组件自更新（300ms 步进），避免高频 setState 重渲染整个场景 */
function AzmHud() {
  const [azm, setAzm] = useState(128.4)
  useEffect(() => {
    const t = setInterval(() => setAzm((a) => (a + 1.2) % 360), 300)
    return () => clearInterval(t)
  }, [])
  return (
    <div
      className="qa3d-mono"
      style={{
        position: 'absolute',
        left: 36,
        top: 26,
        fontSize: 9,
        letterSpacing: '.14em',
        color: 'rgba(253,230,138,.55)',
        zIndex: 5,
      }}
    >
      QIMIN YAOSHU · EVIDENCE COMPENDIUM · AZM {azm.toFixed(1)}°
    </div>
  )
}
