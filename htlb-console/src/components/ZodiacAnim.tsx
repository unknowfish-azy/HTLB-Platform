import { useEffect, useMemo, useRef, useState } from 'react'
import { Play, RotateCcw } from 'lucide-react'
import { cn } from '../lib/utils'

/**
 * 星盘 · 黄道十二宫 3D 演示动画（复刻小红书 ASTROCHART 视频视觉）
 *
 * 视觉对齐：
 *   - 深紫银河星野 + 金色香槟主调
 *   - 倾斜椭圆轨道盘（PITCH 64°）：12 星座 glyph 金徽章均布于轨道环
 *   - 盘面 12 条放射分宫线 + 多重同心虚线轨道
 *   - 九大行星金色光点依次入轨公转（土星带环），太阳居中央发光
 *   - 左下元素/模式统计条（火土风水 / 开创固定变动），当前太阳星座所属元素高亮
 *   - 左上相位图例（合相/六合/刑/拱/冲），顶部金色渐变标题
 *
 * 自动播放：进入页面即从阶段 I 开始，阶段 IV 停留后循环；
 * 当前太阳星座（生日推算或点选）实时高亮，纯 CSS 3D 演绎，娱乐内容。
 */

type Props = {
  /** 当前太阳星座名（如「狮子座」），无则不高亮 */
  activeSign?: string
}

const ZODIAC = [
  { name: '白羊', glyph: '♈', element: '火', mode: '开创' },
  { name: '金牛', glyph: '♉', element: '土', mode: '固定' },
  { name: '双子', glyph: '♊', element: '风', mode: '变动' },
  { name: '巨蟹', glyph: '♋', element: '水', mode: '开创' },
  { name: '狮子', glyph: '♌', element: '火', mode: '固定' },
  { name: '处女', glyph: '♍', element: '土', mode: '变动' },
  { name: '天秤', glyph: '♎', element: '风', mode: '开创' },
  { name: '天蝎', glyph: '♏', element: '水', mode: '固定' },
  { name: '射手', glyph: '♐', element: '火', mode: '变动' },
  { name: '摩羯', glyph: '♑', element: '土', mode: '开创' },
  { name: '水瓶', glyph: '♒', element: '风', mode: '固定' },
  { name: '双鱼', glyph: '♓', element: '水', mode: '变动' },
]

/** 行星：glyph + 公转周期（秒），太阳居中不公转 */
const PLANETS = [
  { glyph: '☽', name: '月亮', r: 84, period: 11 },
  { glyph: '☿', name: '水星', r: 108, period: 15 },
  { glyph: '♀', name: '金星', r: 132, period: 21 },
  { glyph: '♂', name: '火星', r: 156, period: 28 },
  { glyph: '♃', name: '木星', r: 178, period: 38 },
  { glyph: '♄', name: '土星', r: 198, period: 50, ring: true },
  { glyph: '♅', name: '天王星', r: 216, period: 64 },
  { glyph: '♆', name: '海王星', r: 232, period: 80 },
]

const PHASES = [
  { name: '合相', deg: '0°' },
  { name: '六合', deg: '60°' },
  { name: '刑相', deg: '90°' },
  { name: '拱相', deg: '120°' },
  { name: '对分', deg: '180°' },
]

const STAGES = [
  '待机 · 星图唤醒中',
  '阶段 I · 银河展开 · 黄道轨道成形',
  '阶段 II · 十二星座 · 沿轨列阵',
  '阶段 III · 行星入轨 · 各安其位',
  '阶段 IV · 太阳归位 · 生命蓝图点亮',
]

const CSS = `
.za3d-scene{position:relative;height:470px;overflow:hidden;border-radius:14px;
  background:radial-gradient(130% 100% at 50% 30%,#1a1033 0%,#120b26 40%,#080515 75%,#04030a 100%);
  border:1px solid rgba(251,191,36,.18);perspective:1100px}
.za3d-nebula{position:absolute;inset:0;pointer-events:none;
  background:
    radial-gradient(38% 26% at 22% 30%,rgba(147,112,219,.14),transparent 70%),
    radial-gradient(30% 22% at 78% 66%,rgba(186,104,200,.12),transparent 70%),
    radial-gradient(46% 30% at 55% 12%,rgba(94,84,142,.16),transparent 70%)}
.za3d-corner{position:absolute;width:18px;height:18px;border-color:rgba(251,211,141,.5);border-style:solid;border-width:0}
.za3d-world{position:absolute;left:50%;top:56%;width:0;height:0;transform-style:preserve-3d;
  transform:rotateX(64deg)}
.za3d-lift{position:absolute;left:0;top:0;transform-style:preserve-3d;transition:transform 1.1s cubic-bezier(.22,1,.36,1),opacity 1s ease}
.za3d-item{position:absolute;left:0;top:0;transform-style:preserve-3d}
.za3d-circle{position:absolute;border-radius:9999px;left:0;top:0}
.za3d-glyph{display:inline-flex;flex-direction:column;align-items:center;justify-content:center;gap:0;
  transform:rotateX(-64deg);border-radius:9999px;width:34px;height:34px;font-size:16px;
  background:rgba(18,12,30,.85);border:1px solid rgba(251,191,36,.4);color:#fde68a;
  box-shadow:0 0 12px rgba(251,191,36,.18);backdrop-filter:blur(2px)}
.za3d-glyph small{font-size:7px;color:#d6bb7f;line-height:1;margin-top:-1px;letter-spacing:.08em}
.za3d-house{position:absolute;left:0;top:0;width:1px;height:200px;transform-origin:top center;
  background:linear-gradient(to bottom,rgba(251,191,36,.02),rgba(251,191,36,.34));transition:opacity 1s}
.za3d-planet{position:absolute;left:0;top:0;transform-style:preserve-3d}
.za3d-dot{position:absolute;width:22px;height:22px;margin:-11px 0 0 -11px;border-radius:9999px;
  display:flex;align-items:center;justify-content:center;font-size:12px;color:#fde68a;
  background:radial-gradient(circle at 40% 35%,#fef3c7 0%,#fbbf24 55%,#92610e 100%);
  box-shadow:0 0 14px 3px rgba(251,191,36,.5)}
.za3d-dot.ringed::before{content:'';position:absolute;inset:-5px -9px;border-radius:9999px;
  border:1.5px solid rgba(253,230,138,.55);transform:rotate(-18deg)}
.za3d-sun{position:absolute;left:-26px;top:-26px;width:52px;height:52px;border-radius:9999px;
  background:radial-gradient(circle at 42% 38%,#fffbeb 0%,#fcd34d 30%,#b45309 68%,#451a03 100%);
  animation:za3d-pulse 2.6s ease-in-out infinite}
.za3d-title{position:absolute;left:0;right:0;top:9px;text-align:center;font-size:8px;letter-spacing:.34em;
  color:rgba(253,230,138,.7);z-index:5}
.za3d-title-main{position:absolute;left:0;right:0;top:21px;text-align:center;font-size:15px;font-weight:700;
  letter-spacing:.3em;background:linear-gradient(90deg,#fde68a 0%,#fbbf24 50%,#fde68a 100%);
  -webkit-background-clip:text;background-clip:text;color:transparent;
  text-shadow:0 0 22px rgba(251,191,36,.25);z-index:5}
.za3d-cap{position:absolute;left:0;right:0;top:46px;text-align:center;font-size:11px;letter-spacing:.18em;
  color:#e8d49a;text-shadow:0 0 12px rgba(251,191,36,.5);z-index:5;animation:za3d-fade .5s ease}
.za3d-mono{font-family:ui-monospace,SFMono-Regular,Menlo,monospace}
.za3d-star{position:absolute;border-radius:9999px;background:#fef3c7;animation:za3d-twinkle 4s ease-in-out infinite}
.za3d-lit{animation:za3d-lit .55s ease-out both}
.za3d-gold{animation:za3d-gold 1.7s ease-in-out infinite}
@keyframes za3d-spin{to{transform:rotate(360deg)}}
@keyframes za3d-pulse{0%,100%{box-shadow:0 0 22px 6px rgba(252,211,77,.5),0 0 66px 22px rgba(252,211,77,.2)}
  50%{box-shadow:0 0 40px 13px rgba(252,211,77,.85),0 0 110px 38px rgba(252,211,77,.3)}}
@keyframes za3d-twinkle{0%,100%{opacity:.15}50%{opacity:.8}}
@keyframes za3d-lit{from{opacity:.05}to{opacity:1}}
@keyframes za3d-gold{0%,100%{box-shadow:0 0 6px 1px rgba(251,191,36,.5)}50%{box-shadow:0 0 22px 7px rgba(251,191,36,.95)}}
@keyframes za3d-fade{from{opacity:0;transform:translateY(-4px)}to{opacity:1;transform:none}}
@media (prefers-reduced-motion:reduce){.za3d-star{animation:none}}
@media (max-width:640px){.za3d-scene{height:385px}.za3d-world{transform:rotateX(64deg) scale(.7)}
  .za3d-title-main{font-size:12px;letter-spacing:.18em}}
`

export default function ZodiacAnim({ activeSign }: Props) {
  const [stage, setStage] = useState(0)
  const [azm, setAzm] = useState(214.7)
  const timer = useRef<ReturnType<typeof setTimeout> | null>(null)

  // 自动播放 + 循环（各阶段停留加长，肉眼可辨）
  useEffect(() => {
    if (stage >= 1 && stage < 4) {
      const dwell = stage === 1 ? 3200 : stage === 2 ? 2800 : 2800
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

  useEffect(() => {
    const t = setInterval(() => setAzm((a) => (a + 0.4) % 360), 140)
    return () => clearInterval(t)
  }, [])

  const stars = useMemo(
    () =>
      Array.from({ length: 34 }, (_, i) => ({
        left: `${(i * 113 + 19) % 100}%`,
        top: `${(i * 71 + 5) % 100}%`,
        size: i % 6 === 0 ? 2 : 1,
        delay: `${(i % 8) * 0.4}s`,
      })),
    [],
  )

  const activeIdx = ZODIAC.findIndex((z) => activeSign?.startsWith(z.name))
  const show = (minStage: number) => (stage >= minStage ? 1 : 0)
  const elemOf = activeIdx >= 0 ? ZODIAC[activeIdx].element : null

  return (
    <div className="mb-5">
      <style>{CSS}</style>

      <div className="za3d-scene" role="img" aria-label="黄道十二宫星盘 3D 演示">
        {/* 银河星云 */}
        <div className="za3d-nebula" />
        {/* 角标 HUD */}
        <span className="za3d-corner" style={{ left: 10, top: 10, borderLeftWidth: 1, borderTopWidth: 1 }} />
        <span className="za3d-corner" style={{ right: 10, top: 10, borderRightWidth: 1, borderTopWidth: 1 }} />
        <span className="za3d-corner" style={{ left: 10, bottom: 10, borderLeftWidth: 1, borderBottomWidth: 1 }} />
        <span className="za3d-corner" style={{ right: 10, bottom: 10, borderRightWidth: 1, borderBottomWidth: 1 }} />
        <div className="za3d-hud za3d-mono" style={{ position: 'absolute', left: 36, top: 26, fontSize: 9, letterSpacing: '.14em', color: 'rgba(253,230,138,.55)', zIndex: 5 }}>
          ECLIPTIC 23.4° · AZM {azm.toFixed(1)}°
        </div>

        {/* 星空 */}
        {stars.map((s, i) => (
          <span
            key={i}
            className="za3d-star"
            style={{ left: s.left, top: s.top, width: s.size, height: s.size, animationDelay: s.delay }}
          />
        ))}

        {/* 标题层 */}
        <div className="za3d-title za3d-mono">ASTROCHART IN ASTROLOGY · NATAL WHEEL</div>
        <div className="za3d-title-main">人生星盘 · 黄道十二宫</div>
        <div className="za3d-cap za3d-mono" key={stage}>
          <span className="text-amber-300">◆</span> {STAGES[stage]}{' '}
          <span className="text-amber-300">◆</span>
        </div>

        {/* 3D 世界 */}
        <div className="za3d-world">
          {/* 中央太阳 */}
          <div className="za3d-sun" style={{ opacity: stage >= 1 ? 1 : 0.2, transition: 'opacity 1s' }} />

          {/* 分宫放射线 */}
          {stage >= 3 &&
            ZODIAC.map((_, i) => (
              <div
                key={`h${i}`}
                className="za3d-house"
                style={{ transform: `rotate(${i * 30 + 15}deg)`, opacity: stage >= 3 ? 1 : 0 }}
              />
            ))}

          {/* 同心虚线轨道 */}
          {[84, 132, 178, 216].map((r) => (
            <div
              key={r}
              className="za3d-circle"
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

          {/* 黄道主环（金色实线） */}
          <div
            className="za3d-circle"
            style={{
              left: -248,
              top: -248,
              width: 496,
              height: 496,
              border: '1.5px solid rgba(251,191,36,.45)',
              boxShadow: 'inset 0 0 40px rgba(251,191,36,.08), 0 0 26px rgba(251,191,36,.15)',
              opacity: show(1),
              transition: 'opacity 1.2s',
            }}
          />

          {/* 十二星座徽章 */}
          <div className="za3d-lift" style={{ transform: 'translateZ(2px)', opacity: show(2) }}>
            {ZODIAC.map((z, i) => {
              const a = i * 30
              const active = i === activeIdx
              return (
                <div
                  key={z.glyph}
                  className={cn('za3d-item', stage === 2 && 'za3d-lit')}
                  style={{ transform: `rotate(${a}deg) translateY(-248px) rotate(${-a}deg)`, animationDelay: `${i * 110}ms` }}
                >
                  <span
                    className={cn('za3d-glyph', stage === 4 && active && 'za3d-gold')}
                    style={
                      active
                        ? { borderColor: 'rgba(253,230,138,.95)', boxShadow: '0 0 18px 4px rgba(251,191,36,.55)', color: '#fef9c3' }
                        : undefined
                    }
                  >
                    {z.glyph}
                  </span>
                </div>
              )
            })}
          </div>

          {/* 行星公转 */}
          {stage >= 3 &&
            PLANETS.map((p, i) => (
              <div
                key={p.glyph}
                className="za3d-planet"
                style={{ animation: `za3d-spin ${p.period}s linear infinite`, animationDelay: `${-i * 3.7}s`, opacity: 0, transition: 'opacity .8s' }}
                ref={(el) => {
                  if (el && stage === 3) requestAnimationFrame(() => (el.style.opacity = '1'))
                }}
              >
                <div style={{ transform: `rotate(0deg) translateY(-${p.r}px)` }}>
                  <span
                    className={cn('za3d-dot', p.ring && 'ringed', stage === 4 && p.glyph === '♄' && 'za3d-gold')}
                    title={p.name}
                    style={{ animationDelay: `${i * 0.3}s` }}
                  >
                    {p.glyph}
                  </span>
                </div>
              </div>
            ))}
        </div>

        {/* 左上相位图例 */}
        <div className="absolute left-3 top-16 z-[5] hidden flex-col gap-1 rounded-lg border border-amber-300/20 bg-[#120b26]/80 px-2.5 py-2 backdrop-blur-sm sm:flex">
          <div className="za3d-mono text-[8px] tracking-[.2em] text-amber-200/60">主要相位</div>
          {PHASES.map((p) => (
            <div key={p.name} className="za3d-mono flex items-center gap-1.5 text-[9px] text-amber-100/75">
              <span className="inline-block h-px w-3 bg-amber-300/60" />
              {p.name} <span className="text-amber-300/70">{p.deg}</span>
            </div>
          ))}
        </div>

        {/* 左下元素/模式统计条 */}
        <div className="absolute bottom-3 left-3 z-[5] hidden w-[168px] flex-col gap-1.5 rounded-lg border border-amber-300/20 bg-[#120b26]/80 px-3 py-2.5 backdrop-blur-sm sm:flex">
          <div className="za3d-mono text-[8px] tracking-[.2em] text-amber-200/60">元素 · 模式</div>
          {(['火', '土', '风', '水'] as const).map((e) => (
            <div key={e} className="flex items-center gap-1.5">
              <span className={cn('za3d-mono w-3 text-[9px]', elemOf === e ? 'text-amber-300' : 'text-amber-100/60')}>{e}</span>
              <div className="h-1.5 flex-1 overflow-hidden rounded-full bg-white/5">
                <div
                  className={cn('h-full rounded-full transition-all duration-1000', stage >= 4 ? 'w-3/4' : 'w-0')}
                  style={{ background: elemOf === e ? 'linear-gradient(90deg,#fbbf24,#fde68a)' : 'rgba(251,211,141,.4)' }}
                />
              </div>
              <span className="za3d-mono text-[8px] text-amber-100/50">3</span>
            </div>
          ))}
          <div className="za3d-mono mt-0.5 flex items-center gap-1.5 text-[8px] text-amber-100/50">
            {['开创', '固定', '变动'].map((m) => (
              <span key={m} className="rounded border border-amber-300/25 px-1 py-px">{m}</span>
            ))}
          </div>
          {activeSign && (
            <div className="za3d-mono mt-0.5 text-[9px] text-amber-300">
              ☉ 太阳 · {activeSign}
            </div>
          )}
        </div>
      </div>

      {/* 控制条 */}
      <div className="mt-2.5 flex flex-wrap items-center gap-2">
        <button
          className="ht-btn ht-btn-primary !py-1.5"
          onClick={() => {
            setStage(0)
            setTimeout(() => setStage(1), 120)
          }}
        >
          {stage === 0 ? <Play size={13} /> : <RotateCcw size={13} />}
          {stage === 0 ? '播放星盘演示' : '重播'}
        </button>
        <div className="flex items-center gap-1.5">
          {STAGES.map((s, i) => (
            <button
              key={i}
              aria-label={`跳到${s}`}
              title={s}
              onClick={() => setStage(i)}
              className={cn(
                'h-1.5 rounded-full transition-all',
                stage === i ? 'w-6 bg-amber-400' : stage > i ? 'w-1.5 bg-amber-400/50' : 'w-1.5 bg-border',
              )}
            />
          ))}
        </div>
        <span className="ht-muted ml-auto text-[10px] za3d-mono">
          自动循环播放 · 生日推算的太阳星座实时高亮
        </span>
      </div>
    </div>
  )
}
