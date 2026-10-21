import { useEffect, useState } from 'react'
import { ScrollText, RefreshCw, Loader2, AlertTriangle } from 'lucide-react'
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
 * ⚠ 结果属传统术数文化参照，非客观事实判断，页面底部固定展示免责声明。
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

const WUXING_COLOR: Record<string, string> = {
  木: 'text-green-700 dark:text-green-400',
  火: 'text-red-700 dark:text-red-400',
  土: 'text-amber-800 dark:text-amber-500',
  金: 'text-yellow-700 dark:text-yellow-400',
  水: 'text-blue-700 dark:text-blue-400',
}

const PILLAR_LABEL: { key: keyof Pillars; label: string; sub: string }[] = [
  { key: 'year', label: '年柱', sub: '祖上' },
  { key: 'month', label: '月柱', sub: '父母' },
  { key: 'day', label: '日柱', sub: '自身' },
  { key: 'hour', label: '时柱', sub: '子女' },
]

const DEFAULT_CAVEAT = '八字排盘属传统术数的文化参照，非客观事实判断，不可作决策唯一依据。'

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

  return (
    <div className="max-w-4xl mx-auto px-5 md:px-8 py-8">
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

      {chart && pillars && (
        <>
          {/* 四柱 */}
          <div className="grid grid-cols-4 gap-2.5 mb-5">
            {PILLAR_LABEL.map(({ key, label, sub }) => {
              const gz = pillars[key] ?? ''
              const isDay = key === 'day'
              const tg = chart.ten_gods?.[key]
              return (
                <div
                  key={key}
                  className={cn(
                    'ht-card p-3 text-center',
                    isDay && 'ring-1 ring-primary/30 bg-primary/[0.04]',
                  )}
                >
                  <div className="text-[11px] text-muted-foreground">
                    {label}
                    <span className="ml-1 opacity-60">{sub}</span>
                  </div>
                  <div className="font-mono text-2xl tracking-[0.12em] mt-1.5">{gz || '—'}</div>
                  <div className="text-[11px] text-muted-foreground mt-1">
                    {isDay ? '日主' : tenGodText(tg)}
                  </div>
                </div>
              )
            })}
          </div>

          <div className="grid gap-5 md:grid-cols-2">
            {/* 日主强弱 */}
            <section className="ht-card p-5">
              <h2 className="text-sm font-medium mb-3">日主与强弱</h2>
              <dl className="grid grid-cols-[76px_1fr] gap-y-2.5 gap-x-3 text-[13px]">
                <dt className="text-muted-foreground">日主</dt>
                <dd className="font-medium">{chart.day_master}</dd>

                <dt className="text-muted-foreground">强弱</dt>
                <dd>
                  {chart.strength?.label ?? '—'}
                  {chart.strength?.net !== undefined && (
                    <span className="text-muted-foreground">
                      　生扶 {chart.strength.support} / 克泄 {chart.strength.drain} · 净{' '}
                      {chart.strength.net}
                    </span>
                  )}
                </dd>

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
                      <span className="text-muted-foreground">
                        　修正 {chart.solar_correction_min} 分钟
                      </span>
                    </span>
                  ) : (
                    <span className="text-muted-foreground">未修正（未提供经度）</span>
                  )}
                </dd>

                {chart.element_power && (
                  <>
                    <dt className="text-muted-foreground">五行力量</dt>
                    <dd className="flex flex-wrap gap-x-3 gap-y-1">
                      {WUXING_ORDER.map((w) => (
                        <span key={w} className={WUXING_COLOR[w]}>
                          {w} {(chart.element_power as Record<string, number>)?.[w] ?? 0}
                        </span>
                      ))}
                    </dd>
                  </>
                )}
              </dl>

              <h2 className="text-sm font-medium mt-5 mb-2">格局</h2>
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
                  {!!chart.pattern.evidence?.length && (
                    <p className="text-[12px] text-muted-foreground mt-1">
                      {chart.pattern.evidence.join(' · ')}
                    </p>
                  )}
                </>
              ) : (
                <p className="text-[13px] text-muted-foreground">未成格</p>
              )}
            </section>

            {/* 喜用神 */}
            <section className="ht-card p-5">
              <h2 className="text-sm font-medium mb-3">喜用神</h2>
              <div className="grid grid-cols-2 gap-2.5">
                {(
                  [
                    ['用', chart.yongshen?.yong],
                    ['喜', chart.yongshen?.xi],
                    ['忌', chart.yongshen?.ji],
                    ['仇', chart.yongshen?.chou],
                  ] as [string, unknown][]
                ).map(([k, v]) => {
                  const t = joinWuxing(v)
                  return (
                    <div key={k} className="ht-kv">
                      <span>{k}</span>
                      <strong className={WUXING_COLOR[t] ?? ''}>{t}</strong>
                    </div>
                  )
                })}
              </div>
              {chart.yongshen?.xian !== undefined && (
                <p className="text-[12px] text-muted-foreground mt-2">
                  闲神 {joinWuxing(chart.yongshen.xian)}
                  {chart.yongshen.method ? `　取法：${chart.yongshen.method}` : ''}
                </p>
              )}

              <h2 className="text-sm font-medium mt-5 mb-2">调候</h2>
              <p className="text-[13px]">
                {(() => {
                  const g = chart.tiaohou?.gods
                  const arr = Array.isArray(g) ? g : (g as { gans?: string[] })?.gans
                  return arr?.length ? arr.join('、') : '—'
                })()}
                {(() => {
                  const g = chart.tiaohou?.gods as { source?: string } | undefined
                  return g?.source ? (
                    <span className="text-muted-foreground">　依据 {g.source}</span>
                  ) : null
                })()}
              </p>

              <h2 className="text-sm font-medium mt-5 mb-2">神煞与旬空</h2>
              <div className="flex flex-wrap gap-1.5">
                {(chart.shensha ?? []).slice(0, 14).map((s, i) => (
                  <span key={`${s.name}-${i}`} className="ht-tag">
                    {s.name}@{s.pillar}
                  </span>
                ))}
                {!chart.shensha?.length && <span className="text-[13px] text-muted-foreground">无</span>}
              </div>
              {!!chart.xunkong?.length && (
                <p className="text-[12px] text-muted-foreground mt-2">旬空 {chart.xunkong.join('、')}</p>
              )}
            </section>
          </div>

          {/* 大运 */}
          <section className="ht-card p-5 mt-5">
            <h2 className="text-sm font-medium mb-3">
              大运
              <span className="text-muted-foreground font-normal">
                　{chart.dayun?.forward ? '顺行' : '逆行'}
                {startAgeText !== undefined && `　起运 ${startAgeText} 岁`}
              </span>
            </h2>
            <div className="flex flex-wrap gap-2">
              {(chart.dayun?.list ?? []).map((d, i) => (
                <div
                  key={i}
                  className={cn(
                    'rounded-lg border px-3 py-2 text-center min-w-[92px]',
                    chart.current?.dayun_gz === `${d.pillar?.gan ?? ''}${d.pillar?.zhi ?? ''}`
                      ? 'border-primary/40 bg-primary/[0.06]'
                      : 'border-border/60',
                  )}
                >
                  <div className="font-mono text-[15px] tracking-wider">
                    {d.pillar?.gan}
                    {d.pillar?.zhi}
                  </div>
                  <div className="text-[11px] text-muted-foreground mt-0.5">
                    {d.start_age}–{d.end_age} 岁
                  </div>
                  <div className="text-[11px] text-muted-foreground">{d.start_year} 年</div>
                </div>
              ))}
              {!chart.dayun?.list?.length && (
                <p className="text-[13px] text-muted-foreground">未取到大运</p>
              )}
            </div>
          </section>

          {/* 当前节点 */}
          {chart.current?.year_gz && (
            <section className="ht-card p-5 mt-5">
              <h2 className="text-sm font-medium mb-3">
                当前节点
                <span className="text-muted-foreground font-normal">
                  　{chart.current.year} 年（{chart.current.year_gz}）
                  {chart.current.dayun_gz && `　大运 ${chart.current.dayun_gz}（${chart.current.dayun_age}）`}
                </span>
              </h2>

              <div className="grid grid-cols-2 md:grid-cols-4 gap-2.5">
                <div className="ht-kv">
                  <span>流年十神</span>
                  <strong>{chart.current.interaction?.year_ten_god ?? '—'}</strong>
                </div>
                <div className="ht-kv">
                  <span>大运十神</span>
                  <strong>{chart.current.interaction?.dayun_ten_god ?? '—'}</strong>
                </div>
                <div className="ht-kv">
                  <span>流年评分</span>
                  <strong>
                    {chart.current.score?.score ?? '—'}
                    {chart.current.score?.stance && (
                      <span className="text-[12px] font-normal text-muted-foreground">
                        {' '}
                        {chart.current.score.stance}
                      </span>
                    )}
                  </strong>
                </div>
                <div className="ht-kv">
                  <span>喜 / 忌</span>
                  <strong className="text-[13px]">
                    <span className={WUXING_COLOR[chart.current.favorable?.[0] ?? ''] ?? ''}>
                      {chart.current.favorable?.join('') || '—'}
                    </span>
                    {' / '}
                    <span className={WUXING_COLOR[chart.current.unfavorable?.[0] ?? ''] ?? ''}>
                      {chart.current.unfavorable?.join('') || '—'}
                    </span>
                  </strong>
                </div>
              </div>

              {(() => {
                const ia = chart.current?.interaction
                const rel = [
                  ...(ia?.year_zhi_relations ?? []).map(
                    (r) => `${r.zhi ?? ''}${r.kind ?? ''}${r.target ?? ''}`,
                  ),
                  ...(ia?.year_gan_relations ?? []).map(
                    (r) => `${r.gan ?? ''}${r.kind ?? ''}${r.target ?? ''}`,
                  ),
                ]
                if (!rel.length && !ia?.suiyun_binglin) return null
                return (
                  <p className="text-[12px] text-muted-foreground mt-3">
                    流年作用：{rel.join('、') || '—'}
                    {ia?.suiyun_binglin && <span className="ml-2">· 岁运并临（传统认为需谨慎）</span>}
                  </p>
                )
              })()}
            </section>
          )}

          {/* 流年 */}
          {!!chart.liunian?.length && (
            <section className="ht-card p-5 mt-5">
              <h2 className="text-sm font-medium mb-3">流年</h2>
              <div className="flex flex-wrap gap-x-4 gap-y-1.5 text-[12px]">
                {chart.liunian.map((y) => (
                  <span key={y.year} className="font-mono">
                    <span className="text-muted-foreground">{y.year}</span>{' '}
                    {y.pillar?.gan}
                    {y.pillar?.zhi}
                  </span>
                ))}
              </div>
            </section>
          )}

          <p className="ht-muted mt-5 flex items-start gap-1.5 text-[12px]">
            <AlertTriangle className="w-3.5 h-3.5 mt-0.5 shrink-0" />
            <span>
              {DEFAULT_CAVEAT}
              {engine && <span className="block mt-0.5">排盘引擎 {engine}（MIT）</span>}
            </span>
          </p>
        </>
      )}
    </div>
  )
}
