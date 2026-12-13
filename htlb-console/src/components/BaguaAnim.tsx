import { useEffect, useMemo, useState } from 'react'

/**
 * 先天八卦 · 二十八星宿周天图 —— 常驻氛围动画（复刻小红书八卦视频视觉）
 *
 * 视觉特征对齐：
 *   - 深空蓝黑星野 + 全金色线条/文字 + 辉光，无任何 3D 倾斜
 *   - 中心太极阴阳鱼缓慢自转，四灵（青龙/朱雀/白虎/玄武）静守四方
 *   - 八卦卦象环（先天伏羲方位：乾南坤北、离东坎西，上爻朝外）携卦名逆时针缓转
 *   - 六十四卦名环（通行本卦序，竖排居中于环带）同向慢转
 *   - 二十八星宿环（东青龙→北玄武→西白虎→南朱雀）顺时针反向缓转 —— 双环逆转
 *   - 顶部 mono 小字 + 金色渐变大标题 + ◆ 六十四卦名轮换字幕 ◆
 *
 * 纯装饰：内容为易学/天文学常识性符号排布，不参与任何排盘计算。
 */

// 先天八卦（伏羲方位）：乾南(上) 坤北(下) 离东(左) 坎西(右)
// 屏幕角度：0°=正右，顺时针为正；lines[0]=初爻（下爻），1=阳 0=阴
const BAGUA = [
  { name: '乾', lines: [1, 1, 1], angle: 270 },
  { name: '兑', lines: [1, 1, 0], angle: 225 },
  { name: '离', lines: [1, 0, 1], angle: 180 },
  { name: '震', lines: [1, 0, 0], angle: 135 },
  { name: '巽', lines: [0, 1, 1], angle: 315 },
  { name: '坎', lines: [0, 1, 0], angle: 0 },
  { name: '艮', lines: [0, 0, 1], angle: 45 },
  { name: '坤', lines: [0, 0, 0], angle: 90 },
]

// 通行本六十四卦卦序
const GUA64 = [
  '乾为天', '坤为地', '水雷屯', '山水蒙', '水天需', '天水讼', '地水师', '水地比',
  '风天小畜', '天泽履', '地天泰', '天地否', '天火同人', '火天大有', '地山谦', '雷地豫',
  '泽雷随', '山风蛊', '地泽临', '风地观', '火雷噬嗑', '山火贲', '山地剥', '地雷复',
  '天雷无妄', '山天大畜', '山雷颐', '泽风大过', '坎为水', '离为火', '泽山咸', '雷风恒',
  '天山遁', '雷天大壮', '火地晋', '地火明夷', '风火家人', '火泽睽', '水山蹇', '雷水解',
  '山泽损', '风雷益', '泽天夬', '天风姤', '泽地萃', '地风升', '泽水困', '水风井',
  '泽火革', '火风鼎', '震为雷', '艮为山', '风山渐', '雷泽归妹', '雷火丰', '火山旅',
  '巽为风', '兑为泽', '风水涣', '水泽节', '风泽中孚', '雷山小过', '水火既济', '火水未济',
]

// 二十八宿（周天自西向东）：东青龙 → 北玄武 → 西白虎 → 南朱雀
const XIU28 = [
  '角', '亢', '氐', '房', '心', '尾', '箕',
  '斗', '牛', '女', '虚', '危', '室', '壁',
  '奎', '娄', '胃', '昴', '毕', '觜', '参',
  '井', '鬼', '柳', '星', '张', '翼', '轸',
]

// 四灵静守四方（上南下北，左东右西）
const SILING = [
  { name: '朱雀 · 南', a: 270 },
  { name: '白虎 · 西', a: 0 },
  { name: '玄武 · 北', a: 90 },
  { name: '青龙 · 东', a: 180 },
]

const CSS = `
.bg-scene{position:relative;height:480px;overflow:hidden;border-radius:14px;
  background:radial-gradient(115% 85% at 50% 45%,#101527 0%,#090d1a 48%,#04060d 100%);
  border:1px solid rgba(232,198,106,.16)}
.bg-corner{position:absolute;width:18px;height:18px;border-color:rgba(232,198,106,.45);border-style:solid;border-width:0}
.bg-world{position:absolute;left:50%;top:58%;width:0;height:0}
.bg-layer{position:absolute;left:0;top:0}
.bg-item{position:absolute;left:0;top:0}
.bg-center{position:absolute;transform:translate(-50%,-50%)}
.bg-circle{position:absolute;border-radius:9999px}
.bg-kai{font-family:'STKaiti','KaiTi','STSong','SimSun',serif}
.bg-title{position:absolute;left:0;right:0;top:9px;text-align:center;font-size:8px;letter-spacing:.34em;
  color:rgba(232,198,106,.6);z-index:5}
.bg-title-main{position:absolute;left:0;right:0;top:21px;text-align:center;font-size:15px;font-weight:700;
  letter-spacing:.3em;background:linear-gradient(90deg,#f5e2a8 0%,#ddb84e 50%,#f5e2a8 100%);
  -webkit-background-clip:text;background-clip:text;color:transparent;
  text-shadow:0 0 22px rgba(232,198,106,.25);z-index:5}
.bg-cap{position:absolute;left:0;right:0;top:46px;text-align:center;font-size:11px;letter-spacing:.2em;
  color:#ecd189;text-shadow:0 0 12px rgba(232,198,106,.55);z-index:5;animation:bg-fade .5s ease}
.bg-mono{font-family:ui-monospace,SFMono-Regular,Menlo,monospace}
.bg-hud{position:absolute;font-size:9px;letter-spacing:.14em;color:rgba(236,209,137,.5);z-index:5}
.bg-star{position:absolute;border-radius:9999px;background:#f5e2a8;animation:bg-twinkle 4.5s ease-in-out infinite}
.bg-guaname{position:absolute;transform:translate(-50%,-50%);font-size:10px;color:#f0d488;
  text-shadow:0 0 8px rgba(232,198,106,.75)}
.bg-gua{color:#e8c66a}
.bg-vtext{writing-mode:vertical-rl;letter-spacing:1px;font-size:9px;color:rgba(232,198,106,.82);
  text-shadow:0 0 6px rgba(232,198,106,.5)}
.bg-xiu{position:absolute;transform:translate(-50%,-50%);font-size:12px;color:#f5e2a8;
  text-shadow:0 0 9px rgba(232,198,106,.85)}
.bg-siling{position:absolute;transform:translate(-50%,-50%);font-size:9px;letter-spacing:.3em;
  color:rgba(232,198,106,.55);white-space:nowrap;padding-left:.3em}
@keyframes bg-spin-cw{to{transform:rotate(360deg)}}
@keyframes bg-spin-ccw{to{transform:rotate(-360deg)}}
@keyframes bg-twinkle{0%,100%{opacity:.15}50%{opacity:.8}}
@keyframes bg-fade{from{opacity:0;transform:translateY(-4px)}to{opacity:1;transform:none}}
@media (prefers-reduced-motion:reduce){.bg-layer,.bg-star,.bg-taiji svg{animation:none!important}}
@media (max-width:640px){.bg-scene{height:430px}.bg-world{transform:scale(.78)}
  /* 窄屏下顶部 mono 小字与 HUD 读数会折行压到金色标题上，隐藏装饰层只留标题与阶段字幕 */
  .bg-title,.bg-hud{display:none}
  .bg-title-main{top:12px;font-size:13px;letter-spacing:.16em}
  .bg-cap{top:34px;left:50%;right:auto;transform:translateX(-50%);font-size:9px;letter-spacing:.06em;
    white-space:nowrap;padding:2px 8px;border-radius:999px;background:rgba(6,4,16,.8);animation:none}}
`

/** 卦象三爻（lines[0]=初爻在下）：column-reverse 使上爻在视觉最上（朝外摆放时即朝外） */
function GuaSymbol({ lines, size = 18 }: { lines: number[]; size?: number }) {
  const barH = Math.max(2, Math.round(size * 0.13))
  const bar = (
    <div style={{ flex: 1, background: 'currentColor', borderRadius: 1, boxShadow: '0 0 6px rgba(232,198,106,.7)' }} />
  )
  return (
    <div style={{ display: 'flex', flexDirection: 'column-reverse', gap: Math.round(size * 0.18), width: size }}>
      {lines.map((yang, i) =>
        yang ? (
          <div key={i} style={{ display: 'flex', height: barH }}>{bar}</div>
        ) : (
          <div key={i} style={{ display: 'flex', gap: Math.round(size * 0.16), height: barH }}>
            {bar}
            {bar}
          </div>
        ),
      )}
    </div>
  )
}

/** 太极阴阳鱼：金鱼游于夜空，双鱼眼互换，缓慢自转 */
function Taiji({ size = 76 }: { size?: number }) {
  return (
    <svg
      width={size}
      height={size}
      viewBox="-50 -50 100 100"
      className="bg-taiji"
      style={{ animation: 'bg-spin-cw 36s linear infinite', filter: 'drop-shadow(0 0 10px rgba(232,198,106,.5))' }}
    >
      <circle r="48" fill="#0a0f1c" stroke="#e8c66a" strokeWidth="1.6" />
      <path d="M0 48 A24 24 0 0 1 0 0 A24 24 0 0 0 0 -48 A48 48 0 0 1 0 48" fill="#e8c66a" />
      <circle cx="0" cy="24" r="7" fill="#0a0f1c" />
      <circle cx="0" cy="-24" r="7" fill="#e8c66a" />
    </svg>
  )
}

export default function BaguaAnim() {
  const [guaIdx, setGuaIdx] = useState(0)

  // 顶部卦名轮换字幕（视频同款：地泽临 → 雷泽归妹 → …）
  useEffect(() => {
    const t = setInterval(() => setGuaIdx((i) => (i + 1) % GUA64.length), 2600)
    return () => clearInterval(t)
  }, [])

  const stars = useMemo(
    () =>
      Array.from({ length: 30 }, (_, i) => ({
        left: `${(i * 173 + 11) % 100}%`,
        top: `${(i * 97 + 5) % 100}%`,
        size: i % 6 === 0 ? 2 : 1,
        delay: `${(i % 8) * 0.5}s`,
      })),
    [],
  )

  return (
    <div className="mb-5">
      <style>{CSS}</style>

      <div className="bg-scene" role="img" aria-label="先天八卦与二十八星宿周天运转图">
        {/* 角标 HUD */}
        <span className="bg-corner" style={{ left: 10, top: 10, borderLeftWidth: 1, borderTopWidth: 1 }} />
        <span className="bg-corner" style={{ right: 10, top: 10, borderRightWidth: 1, borderTopWidth: 1 }} />
        <span className="bg-corner" style={{ left: 10, bottom: 10, borderLeftWidth: 1, borderBottomWidth: 1 }} />
        <span className="bg-corner" style={{ right: 10, bottom: 10, borderRightWidth: 1, borderBottomWidth: 1 }} />
        <div className="bg-hud bg-mono" style={{ left: 36, top: 26 }}>TAIJI · BAGUA · 64GUA · 28XIU</div>
        <div className="bg-hud bg-mono" style={{ right: 36, top: 26 }}>ORBIT 36s/70s/130s/160s · CCW/CW</div>

        {/* 星空背景 */}
        {stars.map((s, i) => (
          <span
            key={i}
            className="bg-star"
            style={{ left: s.left, top: s.top, width: s.size, height: s.size, animationDelay: s.delay }}
          />
        ))}

        {/* 顶部标题层：mono 小字 + 金色渐变大标题 + 轮换卦名字幕 */}
        <div className="bg-title bg-mono">SYS.XIANTIAN // BAGUA-28XIU CELESTIAL ORRERY</div>
        <div className="bg-title-main">先天八卦 · 二十八星宿周天图</div>
        <div className="bg-cap bg-mono" key={guaIdx}>
          <span className="text-amber-300">◆</span> {GUA64[guaIdx]}{' '}
          <span className="text-amber-300">◆</span>
        </div>

        {/* 周天世界（圆心） */}
        <div className="bg-world">
          {/* 静态层：分隔环 / 外双环 / 刻度 / 四灵 */}
          {[52, 108, 153].map((r, i) => (
            <div
              key={r}
              className="bg-circle"
              style={{
                left: -r,
                top: -r,
                width: r * 2,
                height: r * 2,
                border: `1px ${i === 1 ? 'dashed' : 'solid'} rgba(232,198,106,${i === 1 ? '.3' : '.22'})`,
              }}
            />
          ))}
          {[184, 190].map((r) => (
            <div
              key={r}
              className="bg-circle"
              style={{ left: -r, top: -r, width: r * 2, height: r * 2, border: '1px solid rgba(232,198,106,.3)' }}
            />
          ))}
          {Array.from({ length: 60 }, (_, i) => (
            <div key={i} className="bg-item" style={{ transform: `rotate(${i * 6}deg) translateY(-178px)` }}>
              <span
                style={{
                  display: 'block',
                  width: 1,
                  height: i % 5 === 0 ? 7 : 4,
                  background: i % 5 === 0 ? 'rgba(232,198,106,.65)' : 'rgba(232,198,106,.3)',
                  transform: 'translateX(-50%)',
                }}
              />
            </div>
          ))}
          {SILING.map((s) => (
            <div
              key={s.name}
              className="bg-item"
              style={{ transform: `rotate(${s.a}deg) translateY(-200px) rotate(${-s.a}deg)` }}
            >
              <span className="bg-center bg-siling bg-kai">{s.name}</span>
            </div>
          ))}

          {/* 太极核心（自转） */}
          <div className="bg-layer">
            <div className="bg-center">
              <Taiji />
            </div>
          </div>

          {/* 八卦环：卦象 + 卦名，逆时针缓转 */}
          <div className="bg-layer" style={{ animation: 'bg-spin-ccw 70s linear infinite' }}>
            {BAGUA.map((b) => (
              <div key={b.name}>
                <div className="bg-item" style={{ transform: `rotate(${b.angle}deg) translateY(-80px)` }}>
                  <div className="bg-center bg-gua">
                    <GuaSymbol lines={b.lines} />
                  </div>
                </div>
                <div className="bg-item" style={{ transform: `rotate(${b.angle}deg) translateY(-60px)` }}>
                  <span className="bg-center bg-guaname bg-kai">{b.name}</span>
                </div>
              </div>
            ))}
          </div>

          {/* 六十四卦名环：竖排居中于环带，同向慢转 */}
          <div className="bg-layer" style={{ animation: 'bg-spin-ccw 130s linear infinite' }}>
            {GUA64.map((g, i) => (
              <div
                key={g}
                className="bg-item"
                style={{ transform: `rotate(${270 + i * (360 / 64)}deg) translateY(-130px)` }}
              >
                <span className="bg-center bg-vtext bg-kai">{g}</span>
              </div>
            ))}
          </div>

          {/* 二十八星宿环：顺时针反向缓转 */}
          <div className="bg-layer" style={{ animation: 'bg-spin-cw 160s linear infinite' }}>
            {XIU28.map((x, i) => (
              <div
                key={x}
                className="bg-item"
                style={{ transform: `rotate(${225 - i * (360 / 28)}deg) translateY(-165px)` }}
              >
                <span className="bg-center bg-xiu bg-kai">{x}</span>
              </div>
            ))}
          </div>
        </div>
      </div>

      {/* 底部三格说明条 */}
      <div className="mt-2.5 grid grid-cols-3 gap-2">
        {[
          { tag: '先天之序', val: '乾兑离震巽坎艮坤', sub: '天地定位 · 山泽通气 · 雷风相薄' },
          { tag: '四灵环拱', val: '东青龙 · 南朱雀 · 西白虎 · 北玄武', sub: '各统七宿 · 分主四时' },
          { tag: '周天运转', val: '卦环逆旋 · 星环顺行', sub: '太极居中 · 常驻氛围动画' },
        ].map((it) => (
          <div
            key={it.tag}
            className="rounded-md border border-amber-400/20 bg-[#0a0e1a]/85 px-2 py-1.5 text-center backdrop-blur-sm"
          >
            <div className="bg-mono text-[8px] tracking-[.2em] text-slate-400">【{it.tag}】</div>
            <div className="bg-kai text-[12px] font-bold text-amber-200">{it.val}</div>
            <div className="bg-mono text-[8px] text-slate-500">{it.sub}</div>
          </div>
        ))}
      </div>
    </div>
  )
}
