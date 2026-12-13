import { useEffect, useState } from 'react'
import { ScrollText, RefreshCw, Loader2, AlertTriangle, ChevronDown } from 'lucide-react'
import { api, statusApi } from '../api'
import { cn } from '../lib/utils'

/**
 * 八字排盘页（/bazi）
 *
 * 数据来源：后端 GET /api/htlb/bazi/paipan（htlb-knowledge 薄代理 → 本地 Python bazi_server）。
 * 推导链：出生 → 四柱 → 十神/强弱 → 格局 → 喜用神 → 调候 → 大运流年，底层 tianzhi-core（MIT）。
 *
 * 这是**确定性计算**：同一组输入必得同一结果，全程不调用大模型。这一点是刻意的——
 * 让模型「回忆」干支或用向量去模糊匹配盘面必然产生幻觉，所以排盘和 RAG 检索
 * 走两条互不干扰的通道（"算的归算，查的归查"）。要断语请去 RAG 检索页。
 *
 * 界面分层：四柱主视觉（天干地支按五行着色）→ 四张概览卡 → 大运时间轴 →
 * 流年 → 命盘明细（折叠）。排盘期间展示「起盘」仪式动效，结果逐级淡入。
 *
 * ⚠ 结果属传统术数文化参照，非客观事实判断，页脚以角标形式固定展示。
 */

type Pillars = { year?: string; month?: string; day?: string; hour?: string }

type Ganzhi = { gan?: string; zhi?: string }

type DayunItem = {
  pillar?: Ganzhi
  start_age?: number
  end_age?: number
  start_year?: number
  end_year?: number
}

type LiunianItem = { year?: number; pillar?: Ganzhi }

type Score = { score?: number; stance?: string; ten_god?: string; breakdown?: Record<string, unknown> }

type Chart = {
  input?: { birth?: string; gender?: string; longitude?: number; true_solar?: boolean }
  pillars?: Pillars
  day_master?: string
  solar_time?: string
  solar_correction_min?: number
  late_zi?: string
  ten_gods?: Record<string, unknown>
  strength?: {
    support?: number
    drain?: number
    net?: number
    ratio?: number
    label?: string
    category?: string
    root_note?: string[]
  }
  element_power?: Record<string, number>
  pattern?: {
    name?: string
    ten_god?: string
    gan?: string
    month_zhi?: string
    basis?: string
    transparent_at?: string[]
    evidence?: string[]
  }
  pattern_hits?: { name?: string; role?: string; power?: number }[]
  yongshen?: {
    yong?: unknown
    xi?: unknown
    ji?: unknown
    chou?: unknown
    xian?: unknown
    method?: string
    evidence?: string[]
  }
  tiaohou?: { gods?: { gans?: string[]; source?: string } | string[]; dropped?: string[] }
  shensha?: { name?: string; pillar?: string }[]
  xunkong?: string[]
  dayun?: { start_age?: unknown; forward?: boolean; list?: DayunItem[] }
  liunian?: LiunianItem[]
  current?: {
    year?: number
    year_gz?: string
    dayun_gz?: string
    dayun_age?: string
    favorable?: string[]
    unfavorable?: string[]
    score?: Score
    interaction?: {
      year_ten_god?: string
      dayun_ten_god?: string
      suiyun_binglin?: boolean
      year_zhi_relations?: { zhi?: string; kind?: string; target?: string }[]
      year_gan_relations?: { gan?: string; kind?: string; target?: string }[]
    }
  }
  _quad?: Pillars
}

type PaipanResp = { ok?: boolean; chart?: Chart }

const WUXING_ORDER = ['木', '火', '土', '金', '水'] as const

/** 五行 → 样式类。类里定义 --wx，文字色与色块背景都从它派生 */
const WX_CLS: Record<string, string> = {
  木: 'bz-wx-mu',
  火: 'bz-wx-huo',
  土: 'bz-wx-tu',
  金: 'bz-wx-jin',
  水: 'bz-wx-shui',
}

const GAN_WUXING: Record<string, string> = {
  甲: '木', 乙: '木', 丙: '火', 丁: '火', 戊: '土',
  己: '土', 庚: '金', 辛: '金', 壬: '水', 癸: '水',
}

const ZHI_WUXING: Record<string, string> = {
  子: '水', 丑: '土', 寅: '木', 卯: '木', 辰: '土', 巳: '火',
  午: '火', 未: '土', 申: '金', 酉: '金', 戌: '土', 亥: '水',
}

/** 起盘仪式外环的十二地支 */
const ZHI_RING = ['子', '丑', '寅', '卯', '辰', '巳', '午', '未', '申', '酉', '戌', '亥']

const PILLAR_LABEL: { key: keyof Pillars; label: string; sub: string }[] = [
  { key: 'year', label: '年柱', sub: '祖上' },
  { key: 'month', label: '月柱', sub: '父母' },
  { key: 'day', label: '日柱', sub: '自身' },
  { key: 'hour', label: '时柱', sub: '子女' },
]

const DEFAULT_CAVEAT = '八字排盘属传统术数的文化参照，非客观事实判断，不可作决策唯一依据。'

/** 起盘仪式最短展示时长：本地服务通常几十毫秒返回，太快会一闪而过，失去仪式感 */
const CAST_MIN_MS = 900

/** 喜忌字段可能是字符串也可能是数组，统一拍平显示 */
function joinWuxing(v: unknown): string {
  if (v == null) return '—'
  if (Array.isArray(v)) return v.join('、') || '—'
  return String(v) || '—'
}

function toLocalInput(d: Date): string {
  const p = (n: number) => String(n).padStart(2, '0')
  return `${d.getFullYear()}-${p(d.getMonth() + 1)}-${p(d.getDate())}T${p(d.getHours())}:${p(d.getMinutes())}`
}

/** 十神值可能是字符串，也可能是 {"_error": ...}（子模块失败时 fortune_api 的降级形态） */
function tenGodText(v: unknown): string {
  if (v == null) return '—'
  if (typeof v === 'string') return v
  if (typeof v === 'object' && '_error' in (v as Record<string, unknown>)) return '—'
  return String(v)
}

/** 单个干支按五行着色 */
function GzText({ gz, size = 'md' }: { gz?: string; size?: 'sm' | 'md' }) {
  const gan = gz?.slice(0, 1) ?? ''
  const zhi = gz?.slice(1, 2) ?? ''
  return (
    <span className={cn('font-mono tracking-wider', size === 'sm' ? 'text-[13px]' : 'text-[15px]')}>
      <span className={GAN_WUXING[gan] ? WX_CLS[GAN_WUXING[gan]] : undefined}>{gan || '—'}</span>
      <span className={ZHI_WUXING[zhi] ? WX_CLS[ZHI_WUXING[zhi]] : undefined}>{zhi}</span>
    </span>
  )
}

/** 喜用神等五行值：可识别时渲染为色块，否则原样文本 */
function WuxingValue({ value }: { value: unknown }) {
  const s = joinWuxing(value)
  if (s === '—') return <span className="text-muted-foreground">—</span>
  const parts = s.split(/[、,，/\s]+/).filter(Boolean)
  if (!parts.length || !parts.every((p) => WX_CLS[p])) return <span>{s}</span>
  return (
    <span className="inline-flex flex-wrap items-center gap-1">
      {parts.map((p) => (
        <span
          key={p}
          className={cn('inline-flex h-6 w-6 items-center justify-center rounded-md text-[13px] font-semibold bz-wx-chip', WX_CLS[p])}
        >
          {p}
        </span>
      ))}
    </span>
  )
}

/** 符纹水印：符头三横 + 环 + 十字 + 雷纹 + 符脚，纯线条，颜色继承五行色 */
function TalismanArt() {
  return (
    <svg
      className="bz-talisman"
      viewBox="0 0 60 120"
      fill="none"
      stroke="currentColor"
      strokeWidth="1.7"
      strokeLinecap="round"
      strokeLinejoin="round"
      aria-hidden="true"
    >
      <path d="M18 9h24M15 15h30M20 21h20" />
      <path d="M30 26c-7.4 0-11.5 4-11.5 9.2 0 5 4.1 8.3 11.5 8.3s11.5-3.3 11.5-8.3C41.5 30 37.4 26 30 26Z" />
      <path d="M30 33.5v9.5M26 37.5h8" />
      <path d="M30 48v13M24 54h12M21 61h18" />
      <path d="M20 69l6 8-6 8M40 69l-6 8 6 8" />
      <path d="M30 73v18M24 83h12" />
      <path d="M18 96h24M22 102h16M26 108h8" />
    </svg>
  )
}

/** 四柱卡：天干在上、地支在下，日柱加金框与「日主」角标 */
function PillarCard({
  label,
  sub,
  gz,
  hint,
  isDay,
  delay,
}: {
  label: string
  sub: string
  gz?: string
  hint: string
  isDay: boolean
  delay: number
}) {
  const gan = gz?.slice(0, 1) ?? ''
  const zhi = gz?.slice(1, 2) ?? ''
  const wx = GAN_WUXING[gan] ?? ZHI_WUXING[zhi]
  return (
    <div
      className={cn(
        'ht-card bz-pillar bz-reveal p-2 text-center sm:p-3',
        wx ? WX_CLS[wx] : undefined,
        isDay && 'bz-pillar-day',
      )}
      style={{ animationDelay: `${delay}ms` }}
    >
      <span className="bz-shine" aria-hidden="true" />
      <TalismanArt />
      <span className="bz-edict ht-brush" aria-hidden="true">
        敕令
      </span>
      <span className="bz-seal" aria-hidden="true">
        令
      </span>
      {isDay && <span className="bz-day-badge">日主</span>}

      <div className="relative z-[1]">
        <div className="text-[11px] text-muted-foreground">
          {label}
          <span className="ml-1 opacity-60">{sub}</span>
        </div>
        <div className="mt-2 flex flex-col items-center">
          <span className={cn('bz-gan ht-brush', GAN_WUXING[gan] ? WX_CLS[GAN_WUXING[gan]] : undefined)}>{gan || '—'}</span>
          <span className="bz-pillar-rule" />
          <span className={cn('bz-zhi ht-brush', ZHI_WUXING[zhi] ? WX_CLS[ZHI_WUXING[zhi]] : undefined)}>{zhi || '—'}</span>
        </div>
        <div className="mt-1 text-[10px] text-muted-foreground">
          {GAN_WUXING[gan] ?? '—'} / {ZHI_WUXING[zhi] ?? '—'}
        </div>
        <div className="mt-0.5 text-[11px] text-muted-foreground">{hint}</div>
      </div>
    </div>
  )
}

/** 起盘仪式：三层轨道 + 十二地支环 + 中央太极，纯 CSS 动效 */
function CastingStage() {
  return (
    <div className="ht-card bz-stage mt-5" aria-live="polite">
      <div className="bz-orbit bz-orbit-1" />
      <div className="bz-orbit bz-orbit-2" />
      <div className="bz-orbit bz-orbit-3" />
      <div className="bz-glyph-ring">
        {ZHI_RING.map((z, i) => (
          <span key={z} style={{ transform: `rotate(${i * 30}deg) translateY(-118px)` }}>
            {z}
          </span>
        ))}
      </div>
      <div className="bz-core">☯</div>
      <div className="bz-stage-title ht-brush">正在起盘</div>
      <div className="bz-steps">
        {['立四柱', '定十神', '取格局', '择喜用'].map((t, i) => (
          <span key={t} style={{ animationDelay: `${i * 0.9}s` }}>
            {t}
          </span>
        ))}
      </div>
    </div>
  )
}

export default function Bazi() {
  const [birth, setBirth] = useState(() => toLocalInput(new Date()))
  const [gender, setGender] = useState('male')
  const [city, setCity] = useState('')
  const [luckCount, setLuckCount] = useState(8)

  const [chart, setChart] = useState<Chart | null>(null)
  const [loading, setLoading] = useState(false)
  const [err, setErr] = useState('')
  const [online, setOnline] = useState<boolean | null>(null)
  const [engine, setEngine] = useState('')

  const run = async (override?: Date) => {
    const b = override ? toLocalInput(override) : birth
    const startedAt = Date.now()
    setLoading(true)
    setErr('')
    try {
      const data = (await api('/api/htlb/bazi/paipan', {
        birth: b,
        gender,
        city: city || undefined,
        luckCount,
      })) as PaipanResp | null
      const c = data?.chart
      if (!c || !c.pillars) {
        setChart(null)
        setErr('排盘失败：服务未返回命盘数据')
        return
      }
      // 保证起盘动效至少完整播放一次，避免结果瞬间跳出
      const remain = CAST_MIN_MS - (Date.now() - startedAt)
      if (remain > 0) await new Promise((r) => setTimeout(r, remain))
      setChart(c)
    } catch (e) {
      setChart(null)
      setErr((e as Error).message || '排盘失败')
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    statusApi('/api/htlb/bazi/status')
      .then((s) => {
        const ok = s === 'online'
        setOnline(ok)
        if (ok) run(new Date())
      })
      .catch(() => setOnline(false))
    api('/api/htlb/bazi/health')
      .then((h) => {
        const e = (h as { engine?: string })?.engine
        if (e) setEngine(e)
      })
      .catch(() => undefined)
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [])

  const pillars = chart?.pillars
  const startAge = chart?.dayun?.start_age
  const startAgeText = Array.isArray(startAge) ? startAge[0] : startAge
  const power = (chart?.element_power ?? {}) as Record<string, number>
  const powerMax = Math.max(0, ...WUXING_ORDER.map((w) => Number(power[w] ?? 0)))
  const chartKey = pillars
    ? `${pillars.year ?? ''}-${pillars.month ?? ''}-${pillars.day ?? ''}-${pillars.hour ?? ''}`
    : 'none'

  const tiaohouGans = (() => {
    const g = chart?.tiaohou?.gods
    if (!g) return []
    return Array.isArray(g) ? g : (g.gans ?? [])
  })()
  const tiaohouSource = (() => {
    const g = chart?.tiaohou?.gods
    return !Array.isArray(g) && g ? g.source : undefined
  })()

  const relations = [
    ...(chart?.current?.interaction?.year_zhi_relations ?? []).map(
      (r) => `${r.zhi ?? ''}${r.kind ?? ''}${r.target ?? ''}`,
    ),
    ...(chart?.current?.interaction?.year_gan_relations ?? []).map(
      (r) => `${r.gan ?? ''}${r.kind ?? ''}${r.target ?? ''}`,
    ),
  ]

  return (
    <div className="max-w-4xl mx-auto px-4 py-6 sm:px-5 md:px-8 md:py-8">
      <section className="mb-6 flex items-start justify-between gap-4">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight">八字排盘</h1>
          <p className="ht-muted mt-1.5">
            出生 → 四柱 → 十神/强弱 → 格局 → 喜用神 → 大运流年 · 确定性计算，同输入必得同结果 ·
            本页不调用大模型
          </p>
        </div>
        {online !== null && (
          <span
            className={cn(
              'shrink-0 mt-1 text-[11px] px-2 py-1 rounded-full border',
              online
                ? 'border-primary/25 text-primary bg-primary/10'
                : 'border-border text-muted-foreground bg-black/5 dark:bg-white/5',
            )}
          >
            {online ? '服务在线' : '服务离线'}
          </span>
        )}
      </section>

      {/* 出生信息 */}
      <div className="ht-card p-4 mb-5">
        <div className="flex flex-wrap items-end gap-3">
          <label className="flex flex-col gap-1">
            <span className="text-[11px] text-muted-foreground">出生时间（公历）</span>
            <input
              type="datetime-local"
              className="ht-input !w-auto"
              value={birth}
              onChange={(e) => setBirth(e.target.value)}
            />
          </label>

          <label className="flex flex-col gap-1">
            <span className="text-[11px] text-muted-foreground">性别（决定大运顺逆）</span>
            <select className="ht-input !w-auto" value={gender} onChange={(e) => setGender(e.target.value)}>
              <option value="male">男</option>
              <option value="female">女</option>
            </select>
          </label>

          <label className="flex flex-col gap-1">
            <span className="text-[11px] text-muted-foreground">城市（可选，真太阳时修正）</span>
            <input
              className="ht-input !w-auto"
              placeholder="如：北京"
              value={city}
              onChange={(e) => setCity(e.target.value)}
            />
          </label>

          <label className="flex flex-col gap-1">
            <span className="text-[11px] text-muted-foreground">大运条数</span>
            <select
              className="ht-input !w-auto"
              value={luckCount}
              onChange={(e) => setLuckCount(Number(e.target.value))}
            >
              {[6, 8, 10].map((n) => (
                <option key={n} value={n}>
                  {n}
                </option>
              ))}
            </select>
          </label>

          <button className="ht-btn ht-btn-primary flex items-center gap-1.5" disabled={loading} onClick={() => run()}>
            {loading ? <Loader2 className="w-4 h-4 animate-spin" /> : <ScrollText className="w-4 h-4" />}
            {loading ? '排盘中…' : '排盘'}
          </button>

          <button
            className="ht-btn ht-btn-ghost border border-border flex items-center gap-1.5"
            disabled={loading}
            onClick={() => {
              setBirth(toLocalInput(new Date()))
              run(new Date())
            }}
          >
            <RefreshCw className="w-4 h-4" />
            用此刻
          </button>
        </div>

        {online === false && (
          <p className="mt-3 text-[12px] text-amber-700 dark:text-amber-500">
            本地排盘服务未运行，无法排盘。需先启动：<code>python tools/bazi_server.py</code>
          </p>
        )}
        {err && <p className="mt-3 text-[13px] text-destructive">{err}</p>}
      </div>

      {/* 起盘仪式 */}
      {loading && <CastingStage />}

      {/* 空态 */}
      {!loading && !chart && !err && (
        <div className="ht-card flex flex-col items-center justify-center gap-2 py-16 text-center">
          <div className="text-3xl text-primary/70">☯</div>
          <p className="text-[13px] text-muted-foreground">输入出生时间，点「排盘」起盘</p>
          <p className="text-[11px] text-muted-foreground/70">
            四柱 · 十神 · 格局 · 喜用 · 大运流年，全部由本地确定性引擎计算
          </p>
        </div>
      )}

      {!loading && chart && pillars && (
        <div key={chartKey}>
          {/* 盘面信息 */}
          <div className="mb-3 flex flex-wrap items-center gap-x-3 gap-y-1 text-[11px] text-muted-foreground">
            <span>公历 {chart.input?.birth ?? '—'}</span>
            <span className="opacity-30">·</span>
            <span>{chart.input?.gender === 'female' ? '女' : '男'}</span>
            <span className="opacity-30">·</span>
            <span>
              真太阳时{' '}
              {chart.input?.true_solar && chart.solar_time
                ? `${chart.solar_time}（${chart.solar_correction_min ?? 0} 分）`
                : '未修正'}
            </span>
            {chart.late_zi && (
              <>
                <span className="opacity-30">·</span>
                <span>晚子时 {chart.late_zi}</span>
              </>
            )}
          </div>

          {/* 四柱主视觉 */}
          <div className="grid grid-cols-4 gap-1.5 sm:gap-2.5">
            {PILLAR_LABEL.map(({ key, label, sub }, i) => (
              <PillarCard
                key={key}
                label={label}
                sub={sub}
                gz={pillars[key]}
                isDay={key === 'day'}
                hint={key === 'day' ? (chart.strength?.label ?? '日主') : tenGodText(chart.ten_gods?.[key])}
                delay={i * 70}
              />
            ))}
          </div>

          {/* 概览卡：先给结论，细节折叠到下方 */}
          <div className="mt-5 grid grid-cols-2 gap-2.5 md:grid-cols-4 bz-reveal" style={{ animationDelay: '120ms' }}>
            <div className="ht-kv">
              <span>日主 · 强弱</span>
              <strong className="flex items-baseline gap-1.5">
                <span className={cn('text-[15px]', GAN_WUXING[chart.day_master?.slice(0, 1) ?? ''] ? WX_CLS[GAN_WUXING[chart.day_master!.slice(0, 1)]] : undefined)}>
                  {chart.day_master ?? '—'}
                </span>
                <span className="text-[11px] font-normal text-muted-foreground">
                  {chart.strength?.label ?? '—'}
                </span>
              </strong>
            </div>
            <div className="ht-kv">
              <span>格局</span>
              <strong className="text-[14px]">{chart.pattern?.name ?? '未成格'}</strong>
            </div>
            <div className="ht-kv">
              <span>喜用神</span>
              <strong className="flex flex-wrap items-center gap-x-2 gap-y-1">
                <span className="inline-flex items-center gap-1 text-[11px] font-normal text-muted-foreground">
                  用 <WuxingValue value={chart.yongshen?.yong} />
                </span>
                <span className="inline-flex items-center gap-1 text-[11px] font-normal text-muted-foreground">
                  喜 <WuxingValue value={chart.yongshen?.xi} />
                </span>
              </strong>
            </div>
            <div className="ht-kv">
              <span>流年 {chart.current?.year ?? ''}</span>
              <strong className="flex items-baseline gap-1.5">
                <GzText gz={chart.current?.year_gz} size="sm" />
                <span className="text-[12px] font-normal text-muted-foreground">
                  {chart.current?.score?.score ?? '—'}
                  {chart.current?.score?.stance ? ` · ${chart.current.score.stance}` : ''}
                </span>
              </strong>
            </div>
          </div>

          {/* 五行力量：核心盘面信息，直接放在概览区 */}
          <div className="ht-card bz-reveal mt-2.5 p-4" style={{ animationDelay: '160ms' }}>
            <div className="mb-2 flex flex-wrap items-baseline justify-between gap-2">
              <span className="text-[12px] font-medium">五行力量</span>
              <span className="text-[10px] text-muted-foreground">
                按最大值归一{chart.yongshen?.method ? ` · 取法 ${chart.yongshen.method}` : ''}
              </span>
            </div>
            <div className="grid gap-x-6 gap-y-1.5 md:grid-cols-2">
              {WUXING_ORDER.map((w) => {
                const v = Number(power[w] ?? 0)
                const pct = powerMax > 0 ? (v / powerMax) * 100 : 0
                return (
                  <div key={w} className="flex items-center gap-2">
                    <span className={cn('w-4 text-center text-[12px] font-semibold', WX_CLS[w])}>{w}</span>
                    <div className="h-1.5 flex-1 overflow-hidden rounded-full bg-black/5 dark:bg-white/10">
                      <div className={cn('h-full rounded-full bz-wx-bar', WX_CLS[w])} style={{ width: `${pct}%` }} />
                    </div>
                    <span className="w-9 text-right text-[11px] tabular-nums text-muted-foreground">
                      {Math.round(v * 10) / 10}
                    </span>
                  </div>
                )
              })}
            </div>
          </div>

          {/* 大运时间轴 */}
          <section className="ht-card bz-reveal mt-5 p-5" style={{ animationDelay: '200ms' }}>
            <div className="mb-3 flex flex-wrap items-baseline gap-2">
              <h2 className="text-sm font-medium">大运</h2>
              <span className="text-[11px] text-muted-foreground">
                {chart.dayun?.forward ? '顺行' : '逆行'}
                {startAgeText !== undefined && ` · 起运 ${startAgeText} 岁`}
                {chart.current?.dayun_age && ` · 当前 ${chart.current.dayun_age}`}
              </span>
            </div>

            <div className="bz-rail">
              {(chart.dayun?.list ?? []).map((d, i) => {
                const gz = `${d.pillar?.gan ?? ''}${d.pillar?.zhi ?? ''}`
                const isCur = !!gz && chart.current?.dayun_gz === gz
                return (
                  <div key={i} className={cn('bz-step', isCur && 'bz-step-current')}>
                    <span className="bz-dot" />
                    <div className="bz-step-card">
                      <div className="flex justify-center">
                        <GzText gz={gz} size="sm" />
                      </div>
                      <div className="mt-1 text-[10px] text-muted-foreground">
                        {d.start_age}–{d.end_age} 岁
                      </div>
                      <div className="text-[10px] text-muted-foreground">{d.start_year} 年</div>
                    </div>
                  </div>
                )
              })}
              {!chart.dayun?.list?.length && <p className="text-[13px] text-muted-foreground">未取到大运</p>}
            </div>

            {chart.current?.year_gz && (
              <div className="mt-4 border-t border-border/50 pt-4">
                <div className="grid grid-cols-2 gap-2.5 md:grid-cols-4">
                  <div className="ht-kv">
                    <span>流年十神</span>
                    <strong>{chart.current.interaction?.year_ten_god ?? '—'}</strong>
                  </div>
                  <div className="ht-kv">
                    <span>大运十神</span>
                    <strong>{chart.current.interaction?.dayun_ten_god ?? '—'}</strong>
                  </div>
                  <div className="ht-kv">
                    <span>喜 / 忌</span>
                    <strong className="flex flex-wrap items-center gap-1">
                      <WuxingValue value={chart.current.favorable} />
                      <span className="text-[11px] text-muted-foreground">/</span>
                      <WuxingValue value={chart.current.unfavorable} />
                    </strong>
                  </div>
                  <div className="ht-kv">
                    <span>流年干支</span>
                    <strong>
                      <GzText gz={chart.current.year_gz} size="sm" />
                    </strong>
                  </div>
                </div>
                {(relations.length > 0 || chart.current.interaction?.suiyun_binglin) && (
                  <p className="mt-2 text-[12px] text-muted-foreground">
                    流年作用：{relations.join('、') || '—'}
                    {chart.current.interaction?.suiyun_binglin && (
                      <span className="ml-2">· 岁运并临（传统认为需谨慎）</span>
                    )}
                  </p>
                )}
              </div>
            )}
          </section>

          {/* 流年 */}
          {!!chart.liunian?.length && (
            <section className="ht-card bz-reveal mt-5 p-5" style={{ animationDelay: '260ms' }}>
              <h2 className="mb-3 text-sm font-medium">流年</h2>
              <div className="flex flex-wrap gap-x-3 gap-y-1.5 text-[12px]">
                {chart.liunian.map((y) => {
                  const isCur = y.year === chart.current?.year
                  return (
                    <span
                      key={y.year}
                      className={cn(
                        'inline-flex items-baseline gap-1 rounded px-1.5 py-0.5',
                        isCur && 'bg-primary/10 ring-1 ring-primary/30',
                      )}
                    >
                      <span className="text-muted-foreground tabular-nums">{y.year}</span>
                      <span className="font-mono tracking-wider">
                        <span className={GAN_WUXING[y.pillar?.gan ?? ''] ? WX_CLS[GAN_WUXING[y.pillar!.gan!]] : undefined}>
                          {y.pillar?.gan}
                        </span>
                        <span className={ZHI_WUXING[y.pillar?.zhi ?? ''] ? WX_CLS[ZHI_WUXING[y.pillar!.zhi!]] : undefined}>
                          {y.pillar?.zhi}
                        </span>
                      </span>
                    </span>
                  )
                })}
              </div>
            </section>
          )}

          {/* 命盘明细（折叠，保证可核查字段不丢） */}
          <details className="ht-card bz-more bz-reveal mt-5" style={{ animationDelay: '320ms' }}>
            <summary className="flex items-center justify-between gap-2 px-5 py-3.5">
              <span className="text-sm font-medium">
                命盘明细
                <span className="ml-2 text-[11px] font-normal text-muted-foreground">
                  十神 · 强弱 · 真太阳时 · 神煞 · 旬空
                </span>
              </span>
              <ChevronDown className="bz-chev h-4 w-4 shrink-0 text-muted-foreground" />
            </summary>

            <div className="px-5 pb-5">
              <div className="grid gap-5 md:grid-cols-2">
                {/* 日主与强弱 */}
                <div>
                  <h3 className="mb-2 text-[13px] font-medium">日主与强弱</h3>
                  <dl className="grid grid-cols-[72px_1fr] gap-x-3 gap-y-1.5 text-[13px]">
                    <dt className="text-muted-foreground">日主</dt>
                    <dd className="font-medium">{chart.day_master ?? '—'}</dd>

                    <dt className="text-muted-foreground">强弱</dt>
                    <dd>
                      {chart.strength?.label ?? '—'}
                      {chart.strength?.net !== undefined && (
                        <span className="text-muted-foreground">
                          　生扶 {chart.strength.support} / 克泄 {chart.strength.drain} · 净 {chart.strength.net}
                        </span>
                      )}
                    </dd>

                    {chart.strength?.category && (
                      <>
                        <dt className="text-muted-foreground">类别</dt>
                        <dd>{chart.strength.category}</dd>
                      </>
                    )}

                    {!!chart.strength?.root_note?.length && (
                      <>
                        <dt className="text-muted-foreground">通根</dt>
                        <dd>{chart.strength.root_note.join('、')}</dd>
                      </>
                    )}

                    <dt className="text-muted-foreground">真太阳时</dt>
                    <dd>
                      {chart.input?.true_solar ? (
                        <span>
                          {chart.solar_time}
                          <span className="text-muted-foreground">　修正 {chart.solar_correction_min} 分钟</span>
                        </span>
                      ) : (
                        <span className="text-muted-foreground">未修正（未提供经度）</span>
                      )}
                    </dd>

                    {chart.late_zi && (
                      <>
                        <dt className="text-muted-foreground">晚子时</dt>
                        <dd>{chart.late_zi}</dd>
                      </>
                    )}
                  </dl>
                </div>

                {/* 格局 */}
                <div>
                  <h3 className="mb-2 text-[13px] font-medium">格局</h3>
                  {chart.pattern?.name ? (
                    <>
                      <p className="text-[13px]">
                        <span className="font-medium">{chart.pattern.name}</span>
                        {chart.pattern.basis && (
                          <span className="text-muted-foreground">　{chart.pattern.basis}</span>
                        )}
                        {!!chart.pattern.transparent_at?.length && (
                          <span className="text-muted-foreground">
                            　透干 {chart.pattern.transparent_at.join('、')}
                          </span>
                        )}
                      </p>
                      <p className="mt-1 text-[12px] text-muted-foreground">
                        {[
                          chart.pattern.ten_god,
                          chart.pattern.gan && `${chart.pattern.gan}干`,
                          chart.pattern.month_zhi && `月支${chart.pattern.month_zhi}`,
                        ]
                          .filter(Boolean)
                          .join(' · ') || '—'}
                      </p>
                      {!!chart.pattern.evidence?.length && (
                        <p className="mt-1 text-[12px] text-muted-foreground">{chart.pattern.evidence.join(' · ')}</p>
                      )}
                      {!!chart.pattern_hits?.length && (
                        <div className="mt-2 flex flex-wrap gap-1.5">
                          {chart.pattern_hits.map((h, i) => (
                            <span key={`${h.name}-${i}`} className="ht-tag">
                              {h.name}
                              {h.role ? `·${h.role}` : ''}
                              {typeof h.power === 'number' ? ` ${h.power}` : ''}
                            </span>
                          ))}
                        </div>
                      )}
                    </>
                  ) : (
                    <p className="text-[13px] text-muted-foreground">未成格</p>
                  )}
                </div>

                {/* 调候 · 神煞 · 旬空 */}
                <div className="md:col-span-2">
                  <h3 className="mb-2 text-[13px] font-medium">调候 · 神煞 · 旬空</h3>
                  <p className="text-[13px]">
                    调候 {tiaohouGans.length ? tiaohouGans.join('、') : '—'}
                    {tiaohouSource && <span className="text-muted-foreground">　依据 {tiaohouSource}</span>}
                  </p>
                  {!!chart.tiaohou?.dropped?.length && (
                    <p className="mt-1 text-[12px] text-muted-foreground">弃 {chart.tiaohou.dropped.join('、')}</p>
                  )}
                  {!!chart.yongshen?.evidence?.length && (
                    <p className="mt-1 text-[12px] text-muted-foreground">{chart.yongshen.evidence.join(' · ')}</p>
                  )}

                  <div className="mt-3 flex flex-wrap gap-1.5">
                    {(chart.shensha ?? []).slice(0, 14).map((s, i) => (
                      <span key={`${s.name}-${i}`} className="ht-tag">
                        {s.name}@{s.pillar}
                      </span>
                    ))}
                    {!chart.shensha?.length && <span className="text-[12px] text-muted-foreground">神煞 无</span>}
                  </div>
                  {!!chart.xunkong?.length && (
                    <p className="mt-2 text-[12px] text-muted-foreground">旬空 {chart.xunkong.join('、')}</p>
                  )}
                </div>
              </div>
            </div>
          </details>

          {/* 免责角标 */}
          <div className="mt-5 flex flex-wrap items-center gap-2 text-[11px] text-muted-foreground">
            <span className="inline-flex items-center gap-1 rounded-full border border-border/60 px-2 py-0.5">
              <AlertTriangle className="h-3 w-3" />
              术数文化参照
            </span>
            <span>{DEFAULT_CAVEAT}</span>
            {engine && <span className="opacity-70">· 引擎 {engine}（MIT）</span>}
          </div>
        </div>
      )}
    </div>
  )
}
