import { useEffect, useMemo, useRef, useState } from 'react'
import { Play, RotateCcw } from 'lucide-react'
import { cn } from '../lib/utils'

/**
 * 奇门遁甲 · 九宫八门九星式盘 —— 3D 全息演示动画（复刻小红书式盘视频视觉）
 *
 * 视觉特征对齐：
 *   - 深空海军蓝星野 + 中央太极奇点脉冲辉光
 *   - 倾斜盘面（PITCH 52°，上南下北），地盘为扇区大徽章：三奇品红圆 / 六仪青色圆 + 宫名 + 洛书角标
 *   - 外圈青色刻度环 + 双圆环 + 金色二十四节气文字环
 *   - 阶段 II 起四层盘纵向分离悬浮（天盘九星 / 人盘八门 / 神盘八神 / 地盘六仪），层间细光束贯通
 *   - 顶部「SYS.ASTROLABE」mono 小字 + 金色渐变大标题 + ◆ 阶段字幕 ◆
 *   - 底部三格信息条（值符星 / 值使门 / 旬首），HUD 四角括号 + PITCH/AZM/SYNC 实时读数
 *
 * 自动播放：进入页面即从阶段 I 开始推进，阶段 V 停留后循环；
 * 数据来自确定性排盘结果，仅作可视化演绎，精确盘面以九宫盘数据卡为准。
 */

type AnimGong = {
  gong: string
  gong_name: string
  di_gan: string
  tian_gan: string
  xing: string
  men: string
  shen: string
}

type Props = {
  gongs: AnimGong[]
  zhiFuXing: string
  zhiShiMen: string
  xunShou: string
  juFull: string
  zhiFuGongLanding: string
  zhiShiGong: string
  kong: Set<string>
  maGong: string
}

/** 上南下北（坐北朝南）：0°=正南离九宫，顺时针 45° 一步 */
const ANGLE: Record<string, number> = { '9': 0, '2': 45, '7': 90, '6': 135, '1': 180, '8': 225, '3': 270, '4': 315 }

const JI_MEN = new Set(['休门', '生门', '开门'])
const SAN_QI = new Set(['乙', '丙', '丁'])

const JIE_QI_24 = [
  '冬至', '小寒', '大寒', '立春', '雨水', '惊蛰', '春分', '清明', '谷雨', '立夏', '小满', '芒种',
  '夏至', '小暑', '大暑', '立秋', '处暑', '白露', '秋分', '寒露', '霜降', '立冬', '小雪', '大雪',
]

const STAGES = [
  '待机 · 式盘唤醒中',
  '阶段 I · 地盘 · 太极奇点内爆 · 唤醒洛书九宫矩阵',
  '阶段 II · 天盘九星 · 值符升腾',
  '阶段 III · 人盘八门 · 开阖显化',
  '阶段 IV · 神盘八神 · 遁甲归位',
  '阶段 V · 三奇得使 · 吉格共振',
]

const CSS = `
.qm3d-scene{position:relative;height:480px;overflow:hidden;border-radius:14px;
  background:radial-gradient(120% 90% at 50% 42%,#0b1c36 0%,#071226 45%,#040a18 100%);
  border:1px solid rgba(56,189,248,.18);perspective:1050px}
.qm3d-corner{position:absolute;width:18px;height:18px;border-color:rgba(103,232,249,.5);border-style:solid;border-width:0}
.qm3d-world{position:absolute;left:50%;top:54%;width:0;height:0;transform-style:preserve-3d;
  transform:rotateX(52deg)}
.qm3d-lift{position:absolute;left:0;top:0;transform-style:preserve-3d;transition:transform 1.1s cubic-bezier(.22,1,.36,1),opacity .9s ease}
.qm3d-ring-anim{position:absolute;left:0;top:0;transform-style:preserve-3d;animation:qm3d-sway 9s ease-in-out infinite}
.qm3d-circle{position:absolute;left:-150px;top:-150px;width:300px;height:300px;border-radius:9999px}
.qm3d-sweep{position:absolute;left:-190px;top:-190px;width:380px;height:380px;border-radius:9999px;
  background:conic-gradient(from 0deg,transparent 0 72%,rgba(56,189,248,.22) 86%,transparent 100%);
  animation:qm3d-spin 7s linear infinite;transform-style:flat}
.qm3d-item{position:absolute;left:0;top:0;transform-style:preserve-3d}
.qm3d-badge{display:inline-flex;flex-direction:column;align-items:center;gap:1px;white-space:nowrap;
  transform:rotateX(-52deg);border-radius:8px;padding:2px 7px;font-size:11px;line-height:1.25;
  background:rgba(4,12,26,.82);backdrop-filter:blur(2px)}
.qm3d-core{position:absolute;left:-34px;top:-34px;width:68px;height:68px;border-radius:9999px;
  background:radial-gradient(circle at 42% 38%,#e0faff 0%,#67e8f9 28%,#0891b2 62%,#062e3b 100%);
  animation:qm3d-pulse 2.4s ease-in-out infinite}
.qm3d-core::after{content:'';position:absolute;inset:-14px;border-radius:9999px;
  border:1px dashed rgba(103,232,249,.35);animation:qm3d-spin 10s linear infinite}
.qm3d-beam{position:absolute;left:-1px;bottom:0;width:2px;height:148px;transform-origin:bottom center;
  transform:rotateX(-90deg)}
.qm3d-title{position:absolute;left:0;right:0;top:9px;text-align:center;font-size:8px;letter-spacing:.34em;
  color:rgba(103,232,249,.75);z-index:5}
.qm3d-title-main{position:absolute;left:0;right:0;top:21px;text-align:center;font-size:15px;font-weight:700;
  letter-spacing:.3em;background:linear-gradient(90deg,#fde68a 0%,#fbbf24 50%,#fde68a 100%);
  -webkit-background-clip:text;background-clip:text;color:transparent;
  text-shadow:0 0 22px rgba(251,191,36,.25);z-index:5}
.qm3d-cap{position:absolute;left:0;right:0;top:46px;text-align:center;font-size:11px;letter-spacing:.18em;
  color:#7dd3fc;text-shadow:0 0 12px rgba(56,189,248,.6);z-index:5;animation:qm3d-fade .5s ease}
.qm3d-mono{font-family:ui-monospace,SFMono-Regular,Menlo,monospace}
.qm3d-hud{position:absolute;font-size:9px;letter-spacing:.14em;color:rgba(125,211,252,.55);z-index:5}
.qm3d-star{position:absolute;border-radius:9999px;background:#bae6fd;animation:qm3d-twinkle 4s ease-in-out infinite}
.qm3d-lit{animation:qm3d-lit .6s ease-out both}
.qm3d-gold{animation:qm3d-gold 1.6s ease-in-out infinite}
@keyframes qm3d-sway{0%,100%{transform:rotateZ(-3.5deg)}50%{transform:rotateZ(3.5deg)}}
@keyframes qm3d-spin{to{transform:rotate(360deg)}}
@keyframes qm3d-pulse{0%,100%{box-shadow:0 0 22px 6px rgba(34,211,238,.5),0 0 64px 22px rgba(34,211,238,.22)}
  50%{box-shadow:0 0 42px 14px rgba(34,211,238,.85),0 0 110px 40px rgba(34,211,238,.32)}}
@keyframes qm3d-twinkle{0%,100%{opacity:.18}50%{opacity:.85}}
@keyframes qm3d-lit{from{opacity:.08}to{opacity:1}}
@keyframes qm3d-gold{0%,100%{box-shadow:0 0 5px 1px rgba(251,191,36,.45)}50%{box-shadow:0 0 20px 6px rgba(251,191,36,.95)}}
@keyframes qm3d-beam{0%,100%{opacity:.45}50%{opacity:1}}
@keyframes qm3d-fade{from{opacity:0;transform:translateY(-4px)}to{opacity:1;transform:none}}
@media (prefers-reduced-motion:reduce){.qm3d-ring-anim,.qm3d-sweep,.qm3d-star,.qm3d-core::after{animation:none}}
@media (max-width:640px){.qm3d-scene{height:390px}.qm3d-world{transform:rotateX(52deg) scale(.72)}
  /* 窄屏下顶部 mono 小字与 HUD 读数会折行压到金色标题上，隐藏装饰层只留标题与阶段字幕 */
  .qm3d-title,.qm3d-hud{display:none}
  .qm3d-title-main{top:12px;font-size:13px;letter-spacing:.16em}
  /* 阶段字幕落在盘面顶端徽章上方，加胶囊底避免文字与徽章叠在一起 */
  .qm3d-cap{top:34px;left:50%;right:auto;transform:translateX(-50%);font-size:9px;letter-spacing:.06em;
    white-space:nowrap;padding:2px 8px;border-radius:999px;background:rgba(4,10,24,.78);animation:none}
  .qm3d-foot-tag{font-size:7px;letter-spacing:0;white-space:nowrap}
  .qm3d-foot-sub{display:none}}
`

export default function QimenAnim(props: Props) {
  const [stage, setStage] = useState(0)
  const [sync, setSync] = useState('8.12')
  const [azm, setAzm] = useState(356.3)
  const timer = useRef<ReturnType<typeof setTimeout> | null>(null)

  const byGong = useMemo(() => {
    const m: Record<string, AnimGong> = {}
    props.gongs.forEach((g) => {
      m[g.gong] = g
    })
    return m
  }, [props.gongs])

  const stars = useMemo(
    () =>
      Array.from({ length: 26 }, (_, i) => ({
        left: `${(i * 137 + 13) % 100}%`,
        top: `${(i * 61 + 7) % 100}%`,
        size: i % 5 === 0 ? 2 : 1,
        delay: `${(i % 9) * 0.45}s`,
      })),
    [],
  )

  // 自动播放 + 无限循环：进入页面即唤醒，阶段 V 停留后回到阶段 I
  useEffect(() => {
    if (stage >= 1 && stage < 5) {
      timer.current = setTimeout(() => setStage((s) => s + 1), stage === 1 ? 2600 : 2000)
    } else if (stage === 5) {
      timer.current = setTimeout(() => setStage(1), 5200)
    }
    return () => {
      if (timer.current) clearTimeout(timer.current)
    }
  }, [stage])

  useEffect(() => {
    const t = setTimeout(() => setStage(1), 400)
    return () => clearTimeout(t)
  }, [])

  // HUD 读数跳动
  useEffect(() => {
    const t1 = setInterval(() => setSync((8 + Math.random() * 34).toFixed(2)), 900)
    const t2 = setInterval(() => setAzm((a) => (a + 0.5) % 360), 120)
    return () => {
      clearInterval(t1)
      clearInterval(t2)
    }
  }, [])

  const play = () => {
    setStage(0)
    setTimeout(() => setStage(1), 120)
  }

  const g = (n: string) => byGong[n]
  const show = (minStage: number) => (stage >= minStage ? 1 : 0)

  return (
    <div className="mb-5">
      <style>{CSS}</style>

      <div className="qm3d-scene" role="img" aria-label="奇门遁甲九宫八门九星式盘 3D 演示">
        {/* 角标 HUD */}
        <span className="qm3d-corner" style={{ left: 10, top: 10, borderLeftWidth: 1, borderTopWidth: 1 }} />
        <span className="qm3d-corner" style={{ right: 10, top: 10, borderRightWidth: 1, borderTopWidth: 1 }} />
        <span className="qm3d-corner" style={{ left: 10, bottom: 10, borderLeftWidth: 1, borderBottomWidth: 1 }} />
        <span className="qm3d-corner" style={{ right: 10, bottom: 10, borderRightWidth: 1, borderBottomWidth: 1 }} />
        <div className="qm3d-hud qm3d-mono" style={{ left: 36, top: 26 }}>X:+000 · Z:+010</div>
        <div className="qm3d-hud qm3d-mono" style={{ right: 36, top: 26 }}>
          PITCH 52.0° · AZM {azm.toFixed(1)}° · SYNC {stage === 5 ? '99.9' : sync}%
        </div>

        {/* 星空背景 */}
        {stars.map((s, i) => (
          <span
            key={i}
            className="qm3d-star"
            style={{ left: s.left, top: s.top, width: s.size, height: s.size, animationDelay: s.delay }}
          />
        ))}

        {/* 顶部标题层：mono 小字 + 金色渐变大标题 + 阶段字幕 */}
        <div className="qm3d-title qm3d-mono">SYS.ASTROLABE // QIMEN-DUNJIA 9D QUANTUM INTERFEROMETER</div>
        <div className="qm3d-title-main">奇门遁甲 · 九宫八门九星式盘</div>
        <div className="qm3d-cap qm3d-mono" key={stage}>
          <span className="text-amber-300">◆</span> {STAGES[stage]}{' '}
          <span className="text-amber-300">◆</span>
        </div>

        {/* 3D 世界 */}
        <div className="qm3d-world">
          {/* 太极奇点核心 */}
          <div
            className="qm3d-core"
            style={{ opacity: stage >= 1 ? 1 : 0.25, transition: 'opacity .9s' }}
          />
          {/* 五居中央（洛书中宫标注） */}
          {stage >= 1 && (
            <div className="qm3d-item" style={{ transform: 'translateZ(4px)' }}>
              <span
                className="qm3d-badge qm3d-lit"
                style={{ border: 'none', background: 'transparent', fontSize: 8, color: 'rgba(251,191,36,.85)', padding: 0, animationDelay: '2.2s' }}
              >
                五居中央
              </span>
            </div>
          )}

          {/* 地盘：扇区宫徽章 + 刻度环 + 双环 + 二十四节气 */}
          <div className="qm3d-lift" style={{ transform: 'translateZ(2px)', opacity: show(1) }}>
            <div className="qm3d-ring-anim" style={{ animationDelay: '0s' }}>
              {/* 主环 + 外实环 + 金虚线环 */}
              <div className="qm3d-circle" style={{ border: '1.5px solid rgba(56,189,248,.4)', boxShadow: 'inset 0 0 30px rgba(56,189,248,.12), 0 0 22px rgba(56,189,248,.14)' }} />
              <div className="qm3d-circle" style={{ left: -196, top: -196, width: 392, height: 392, border: '1px solid rgba(56,189,248,.25)' }} />
              <div className="qm3d-circle" style={{ left: -186, top: -186, width: 372, height: 372, border: '1px dashed rgba(251,191,36,.28)' }} />
              {/* 青色刻度环（60 格，每 5 格长刻度） */}
              {Array.from({ length: 60 }, (_, i) => (
                <div key={i} className="qm3d-item" style={{ transform: `rotate(${i * 6}deg) translateY(-172px)` }}>
                  <span
                    style={{
                      display: 'block',
                      width: 1,
                      height: i % 5 === 0 ? 7 : 4,
                      background: i % 5 === 0 ? 'rgba(103,232,249,.6)' : 'rgba(103,232,249,.3)',
                    }}
                  />
                </div>
              ))}
              {/* 八宫扇区大徽章：地盘干为主字（三奇品红 / 六仪青），宫名 + 洛书角标 */}
              {Object.keys(ANGLE).map((n, idx) => {
                const gg = g(n)
                const gan = gg?.di_gan || ''
                const qi = SAN_QI.has(gan[0])
                const kong = props.kong.has(n)
                const isMa = props.maGong === n
                return (
                  <div
                    key={n}
                    className={cn('qm3d-item', stage === 1 && 'qm3d-lit')}
                    style={{ transform: `rotate(${ANGLE[n]}deg) translateY(-150px) rotate(${-ANGLE[n]}deg)`, animationDelay: `${idx * 180}ms` }}
                  >
                    <span
                      className="qm3d-badge"
                      style={{
                        minWidth: 46,
                        borderRadius: 999,
                        padding: '3px 9px 4px',
                        borderColor: kong ? 'rgba(148,163,184,.4)' : qi ? 'rgba(244,114,182,.75)' : 'rgba(34,211,238,.6)',
                        borderStyle: kong ? 'dashed' : 'solid',
                        boxShadow: kong ? undefined : `0 0 14px ${qi ? 'rgba(244,114,182,.35)' : 'rgba(34,211,238,.3)'}`,
                        opacity: kong ? 0.55 : 1,
                      }}
                    >
                      <em style={{ fontStyle: 'normal', fontSize: 8, color: '#fbbf24', alignSelf: 'flex-end', lineHeight: 1 }}>{n}</em>
                      <b style={{ fontSize: 16, lineHeight: 1.15, color: kong ? '#94a3b8' : qi ? '#f9a8d4' : '#a5f3fc' }}>{gan || '—'}</b>
                      <span style={{ fontSize: 8, color: '#94a3b8', lineHeight: 1.2 }}>
                        {gg?.gong_name || ''}{n}宫{isMa ? ' · 驿马' : ''}
                      </span>
                    </span>
                  </div>
                )
              })}
              {/* 二十四节气金环 */}
              {JIE_QI_24.map((jq, i) => {
                const a = 180 + i * 15
                return (
                  <div key={jq} className="qm3d-item" style={{ transform: `rotate(${a}deg) translateY(-210px) rotate(${-a}deg)` }}>
                    <span className="qm3d-badge" style={{ border: 'none', background: 'transparent', padding: 0, fontSize: 8, color: 'rgba(251,191,36,.75)' }}>
                      {jq}
                    </span>
                  </div>
                )
              })}
              <div className="qm3d-sweep" />
            </div>
          </div>

          {/* 神盘：八神 */}
          <div className="qm3d-lift" style={{ transform: `translateZ(${stage >= 4 ? 46 : 4}px)`, opacity: show(4) }}>
            <div className="qm3d-ring-anim" style={{ animationDelay: '-2s' }}>
              <div className="qm3d-circle" style={{ border: '1px solid rgba(167,139,250,.4)', boxShadow: '0 0 18px rgba(167,139,250,.14)' }} />
              {Object.keys(ANGLE).map((n) => (
                <div key={n} className="qm3d-item" style={{ transform: `rotate(${ANGLE[n]}deg) translateY(-150px) rotate(${-ANGLE[n]}deg)` }}>
                  <span className="qm3d-badge" style={{ borderColor: 'rgba(167,139,250,.55)', color: '#ddd6fe' }}>
                    <b style={{ fontSize: 11, fontWeight: 600 }}>{g(n)?.shen || '—'}</b>
                  </span>
                </div>
              ))}
            </div>
          </div>

          {/* 人盘：八门（三吉门金色） */}
          <div className="qm3d-lift" style={{ transform: `translateZ(${stage >= 3 ? 92 : 6}px)`, opacity: show(3) }}>
            <div className="qm3d-ring-anim" style={{ animationDelay: '-4s' }}>
              <div className="qm3d-circle" style={{ border: '1px solid rgba(236,72,153,.4)', boxShadow: '0 0 18px rgba(236,72,153,.14)' }} />
              {Object.keys(ANGLE).map((n) => {
                const men = g(n)?.men || '—'
                const ji = JI_MEN.has(men)
                return (
                  <div key={n} className="qm3d-item" style={{ transform: `rotate(${ANGLE[n]}deg) translateY(-150px) rotate(${-ANGLE[n]}deg)` }}>
                    <span
                      className={cn('qm3d-badge', stage === 5 && ji && 'qm3d-gold')}
                      style={{
                        borderColor: ji ? 'rgba(251,191,36,.7)' : 'rgba(236,72,153,.5)',
                        color: ji ? '#fde68a' : '#fbcfe8',
                      }}
                    >
                      <b style={{ fontSize: 12, fontWeight: 700 }}>{men}</b>
                      {ji && <em style={{ fontStyle: 'normal', fontSize: 8, color: '#fbbf24' }}>三吉门</em>}
                    </span>
                  </div>
                )
              })}
            </div>
          </div>

          {/* 天盘：九星 + 天盘干 + 螺旋虚线轨道 */}
          <div className="qm3d-lift" style={{ transform: `translateZ(${stage >= 2 ? 138 : 8}px)`, opacity: show(2) }}>
            <div className="qm3d-ring-anim" style={{ animationDelay: '-6s' }}>
              <div className="qm3d-circle" style={{ border: '1px solid rgba(34,211,238,.5)', boxShadow: '0 0 22px rgba(34,211,238,.2)' }} />
              <div
                className="qm3d-circle"
                style={{ left: -132, top: -132, width: 264, height: 264, border: '1px dashed rgba(103,232,249,.35)', animation: 'qm3d-spin 16s linear infinite' }}
              />
              {Object.keys(ANGLE).map((n, i) => {
                const gg = g(n)
                const isZhiFu = props.zhiFuGongLanding === n
                return (
                  <div key={n} className="qm3d-item" style={{ transform: `rotate(${ANGLE[n]}deg) translateY(-150px) rotate(${-ANGLE[n]}deg)` }}>
                    <span
                      className="qm3d-badge"
                      style={{
                        borderColor: isZhiFu ? 'rgba(34,211,238,.9)' : 'rgba(56,189,248,.45)',
                        color: '#a5f3fc',
                        animation: `qm3d-twinkle 3s ease-in-out ${i * 0.35}s infinite`,
                      }}
                    >
                      <b style={{ fontSize: 12, fontWeight: 700 }}>{gg?.xing || '—'}</b>
                      <i style={{ fontStyle: 'normal', fontSize: 10, fontWeight: 700, color: '#f472b6' }}>{gg?.tian_gan || ''}</i>
                      {isZhiFu && <em style={{ fontStyle: 'normal', fontSize: 8, color: '#22d3ee' }}>值符</em>}
                    </span>
                  </div>
                )
              })}
            </div>
          </div>

          {/* 层间光束：阶段 II 起细线贯通，阶段 V 值符/值使增强脉冲 + 顶标 */}
          {stage >= 2 &&
            [
              { n: props.zhiFuGongLanding, label: '值符', color: '#22d3ee' },
              { n: props.zhiShiGong, label: '值使', color: '#f472b6' },
            ].map(
              (b) =>
                ANGLE[b.n] != null && (
                  <div key={b.label} className="qm3d-item" style={{ transform: `rotate(${ANGLE[b.n]}deg) translateY(-150px)` }}>
                    <div
                      className="qm3d-beam"
                      style={{
                        background: `linear-gradient(to top, transparent, ${b.color}${stage === 5 ? '' : '55'})`,
                        animation: stage === 5 ? 'qm3d-beam 1.6s ease-in-out infinite' : undefined,
                      }}
                    />
                    {stage === 5 && (
                      <div style={{ transform: 'translateZ(150px)' }}>
                        <span className="qm3d-badge" style={{ borderColor: b.color, color: b.color, fontSize: 10, animation: 'qm3d-beam 1.6s ease-in-out infinite' }}>
                          <b style={{ fontWeight: 700 }}>{b.label}</b>
                        </span>
                      </div>
                    )}
                  </div>
                ),
            )}
        </div>

        {/* 底部信息条：值符星 / 值使门 / 旬首（含视频同款小注释） */}
        <div className="absolute inset-x-3 bottom-3 z-[5] grid grid-cols-3 gap-2">
          {[
            { tag: '天盘九星 · 值符', val: props.zhiFuXing, sub: `配${props.zhiFuGongLanding}宫 · 统摄周天星轨`, color: '#67e8f9' },
            { tag: '人盘八门 · 值使', val: props.zhiShiMen, sub: `落${props.zhiShiGong}宫 · 三奇合局开阖`, color: '#f9a8d4' },
            { tag: '地盘六仪 · 旬首', val: props.xunShou, sub: `${props.juFull} · 阴阳顺逆妙机`, color: '#fbbf24' },
          ].map((it) => (
            <div key={it.tag} className="rounded-md border border-cyan-400/25 bg-[#071427]/85 px-2 py-1.5 text-center backdrop-blur-sm">
              <div className="qm3d-foot-tag text-[8px] tracking-[.2em] text-slate-400 qm3d-mono">【{it.tag}】</div>
              <div className="text-[13px] font-bold qm3d-mono" style={{ color: it.color }}>{it.val}</div>
              <div className="qm3d-foot-sub text-[8px] text-slate-500 qm3d-mono">{it.sub}</div>
            </div>
          ))}
        </div>
      </div>

      {/* 控制条 */}
      <div className="mt-2.5 flex flex-wrap items-center gap-2">
        <button className="ht-btn ht-btn-primary !py-1.5" onClick={play}>
          {stage === 0 ? <Play size={13} /> : <RotateCcw size={13} />}
          {stage === 0 ? '播放式盘演示' : '重播'}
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
                stage === i ? 'w-6 bg-cyan-400' : stage > i ? 'w-1.5 bg-cyan-400/50' : 'w-1.5 bg-border',
              )}
            />
          ))}
        </div>
        <span className="ht-muted ml-auto text-[10px] qm3d-mono">
          自动循环播放 · 精确盘面见下方九宫盘
        </span>
      </div>
    </div>
  )
}
