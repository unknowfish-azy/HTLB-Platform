import { useEffect, useMemo, useState } from 'react'
import { CalendarDays, ChevronLeft, ChevronRight, Loader2, X } from 'lucide-react'
import { api } from '../api'
import { cn } from '../lib/utils'

/**
 * 日历通书页（/calendar）
 *
 * 数据来源是知识库 G 模块（2025–2027 共 1095 天日课），不是现算的——
 * 所以本页属于「检索」而非「测算」：同一天永远是同一份内容，可核对、可引证。
 *
 * 与检索页的分工：日历要的是「某一天到底写了什么」，日期是确定值，
 * 走 /api/htlb/rag/days 的精确区间查询；用 BM25 查日历会出现
 * 「问 2026-10-28 返回 2026-11-03」这种日期漂移，因为排序只看词面像不像。
 */

type DayBrief = {
  chunk_id: string
  date: string
  week: string
  xingzuo: string
  ganzhi: string
  nayin: string
  yi: string[]
  ji: string[]
  chong: string
  sha: string
  cai: string
  xi: string
  fu: string
  tianshen: string
  tianshen_luck: string
  zhixing: string
  xiu: string
  xiu_luck: string
  jieqi: string
  festivals: string[]
  ji_shi: string[]
  nine_star: string
  wuhou: string
}

type DayFull = DayBrief & { title: string; body: string; source: string; license: string }

/** 语料覆盖范围：超出这两头的日期库里没有，翻月时要拦住而不是返回空白 */
const MIN = { y: 2025, m: 1 }
const MAX = { y: 2027, m: 12 }

const WEEK_HEAD = ['日', '一', '二', '三', '四', '五', '六']

/** 地支 → 时段，用于把 ji_shi（['子','丑']）翻成人能读的时辰 */
const SHICHEN: Record<string, string> = {
  子: '23-01',
  丑: '01-03',
  寅: '03-05',
  卯: '05-07',
  辰: '07-09',
  巳: '09-11',
  午: '11-13',
  未: '13-15',
  申: '15-17',
  酉: '17-19',
  戌: '19-21',
  亥: '21-23',
}

const pad = (n: number) => String(n).padStart(2, '0')
const ymKey = (y: number, m: number) => y * 100 + m

export default function Calendar() {
  const today = useMemo(() => new Date(), [])
  const todayStr = `${today.getFullYear()}-${pad(today.getMonth() + 1)}-${pad(today.getDate())}`

  const [year, setYear] = useState(() => {
    const y = today.getFullYear()
    return y < MIN.y ? MIN.y : y > MAX.y ? MAX.y : y
  })
  const [month, setMonth] = useState(() => {
    if (today.getFullYear() < MIN.y || today.getFullYear() > MAX.y) return 1
    return today.getMonth() + 1
  })

  const [days, setDays] = useState<DayBrief[]>([])
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')
  const [picked, setPicked] = useState<DayFull | null>(null)
  const [pickLoading, setPickLoading] = useState(false)

  const from = `${year}-${pad(month)}-01`
  const to = `${year}-${pad(month)}-${pad(new Date(year, month, 0).getDate())}`

  // 整月日课
  useEffect(() => {
    let alive = true
    setLoading(true)
    setError('')
    api('/api/htlb/rag/days', { from, to })
      .then((d: any) => {
        if (!alive) return
        setDays((d && d.days) || [])
      })
      .catch((e: any) => alive && setError(e?.message || '日课加载失败'))
      .finally(() => alive && setLoading(false))
    return () => {
      alive = false
    }
  }, [from, to])

  const byDate = useMemo(() => {
    const m = new Map<string, DayBrief>()
    days.forEach((d) => m.set(d.date, d))
    return m
  }, [days])

  /** 月历格子：1 号前面补空白，最后补到整周 */
  const cells = useMemo(() => {
    const firstDow = new Date(year, month - 1, 1).getDay()
    const total = new Date(year, month, 0).getDate()
    const out: (string | null)[] = Array(firstDow).fill(null)
    for (let d = 1; d <= total; d++) out.push(`${year}-${pad(month)}-${pad(d)}`)
    while (out.length % 7 !== 0) out.push(null)
    return out
  }, [year, month])

  const shiftMonth = (delta: number) => {
    let y = year
    let m = month + delta
    if (m < 1) {
      y -= 1
      m = 12
    } else if (m > 12) {
      y += 1
      m = 1
    }
    if (ymKey(y, m) < ymKey(MIN.y, MIN.m) || ymKey(y, m) > ymKey(MAX.y, MAX.m)) return
    setYear(y)
    setMonth(m)
    setPicked(null)
  }

  const pickDay = async (date: string) => {
    const brief = byDate.get(date)
    if (!brief) return
    setPickLoading(true)
    try {
      const d: any = await api('/api/htlb/rag/days', { from: date, to: date, full: true })
      setPicked((d?.days?.[0] as DayFull) || null)
    } catch (e: any) {
      setError(e?.message || '日课详情加载失败')
    } finally {
      setPickLoading(false)
    }
  }

  const luckClass = (luck?: string) =>
    luck === '吉'
      ? 'text-emerald-600 dark:text-emerald-400'
      : luck === '凶'
        ? 'text-red-600 dark:text-red-400'
        : 'text-muted-foreground'

  return (
    <div className="mx-auto max-w-4xl px-5 py-8 md:px-8">
      <section className="mb-5">
        <h1 className="text-2xl font-semibold tracking-tight">日历通书</h1>
        <p className="ht-muted mt-1.5">
          每日宜忌、冲煞、财神喜神方位与十二时辰吉凶 · 知识库 G 模块（2025–2027 共 1095 天），
          逐日可核对，不调用大模型
        </p>
      </section>

      {/* 月历 */}
      <div className="ht-card mb-4 p-4">
        <header className="mb-3 flex items-center justify-between">
          <div className="flex items-center gap-2">
            <CalendarDays size={15} className="text-primary" />
            <span className="text-[15px] font-medium">
              {year} 年 {month} 月
            </span>
            {loading && <Loader2 size={13} className="animate-spin text-muted-foreground" />}
          </div>
          <div className="flex items-center gap-1">
            <button
              className="ht-btn ht-btn-ghost !px-2"
              onClick={() => shiftMonth(-1)}
              disabled={ymKey(year, month) <= ymKey(MIN.y, MIN.m)}
              title="上一月"
            >
              <ChevronLeft size={14} />
            </button>
            <button
              className="ht-btn ht-btn-ghost !px-2 text-[12px]"
              onClick={() => {
                const y = today.getFullYear()
                const m = today.getMonth() + 1
                if (ymKey(y, m) >= ymKey(MIN.y, MIN.m) && ymKey(y, m) <= ymKey(MAX.y, MAX.m)) {
                  setYear(y)
                  setMonth(m)
                  setPicked(null)
                }
              }}
            >
              回到今天
            </button>
            <button
              className="ht-btn ht-btn-ghost !px-2"
              onClick={() => shiftMonth(1)}
              disabled={ymKey(year, month) >= ymKey(MAX.y, MAX.m)}
              title="下一月"
            >
              <ChevronRight size={14} />
            </button>
          </div>
        </header>

        <div className="grid grid-cols-7 gap-1 text-center">
          {WEEK_HEAD.map((w, i) => (
            <div
              key={w}
              className={cn(
                'pb-1 text-[11px]',
                i === 0 || i === 6 ? 'text-red-500/80' : 'text-muted-foreground',
              )}
            >
              {w}
            </div>
          ))}
          {cells.map((date, i) => {
            const d = date ? byDate.get(date) : undefined
            const isToday = date === todayStr
            const isPick = picked && date === picked.date
            const dow = i % 7
            return (
              <button
                key={date || `pad-${i}`}
                disabled={!d}
                onClick={() => date && pickDay(date)}
                className={cn(
                  'flex h-[58px] flex-col items-center justify-start rounded-lg border px-1 py-1 text-left transition-colors sm:h-[74px] sm:py-1.5',
                  !d && 'border-transparent',
                  d && 'border-border/50 hover:border-primary/40 hover:bg-black/[0.02] dark:hover:bg-white/[0.04]',
                  isPick && 'border-primary/60 bg-primary/10',
                  isToday && !isPick && 'border-primary/40',
                )}
              >
                {d && date && (
                  <>
                    <span
                      className={cn(
                        'text-[12px] font-medium leading-none',
                        isToday && 'text-primary',
                        !isToday && (dow === 0 || dow === 6) && 'text-red-500/90',
                      )}
                    >
                      {Number(date.slice(8, 10))}
                    </span>
                    {d.jieqi ? (
                      <span className="mt-1 rounded bg-emerald-500/15 px-1 text-[9px] leading-[14px] text-emerald-700 dark:text-emerald-300">
                        {d.jieqi}
                      </span>
                    ) : d.festivals?.length ? (
                      <span className="mt-1 rounded bg-red-500/15 px-1 text-[9px] leading-[14px] text-red-600 dark:text-red-300">
                        {d.festivals[0]}
                      </span>
                    ) : null}
                    <span className="mt-1 hidden w-full truncate text-center text-[9px] leading-[12px] text-emerald-600/90 dark:text-emerald-400/80 sm:block">
                      宜 {(d.yi || []).slice(0, 2).join('·') || '—'}
                    </span>
                    <span className="hidden w-full truncate text-center text-[9px] leading-[12px] text-red-500/80 sm:block">
                      忌 {(d.ji || []).slice(0, 2).join('·') || '—'}
                    </span>
                  </>
                )}
              </button>
            )
          })}
        </div>

        <p className="ht-muted mt-2.5 text-[11px]">
          点任一天看完整日课（干支、冲煞、方位、十二时辰吉凶）。语料覆盖 2025-01-01 ~ 2027-12-31，
          超出范围无数据。
        </p>
      </div>

      {error && (
        <div className="mb-4 rounded-lg border border-red-300/50 bg-red-50 px-3 py-2 text-[12px] text-red-700 dark:border-red-500/30 dark:bg-red-500/10 dark:text-red-300">
          {error}
          <span className="ml-1 opacity-70">（本地 RAG 服务需在运行：tools/rag_server.py，5101）</span>
        </div>
      )}

      {/* 当日详情 */}
      {picked && (
        <section className="ht-card p-4">
          <header className="mb-3 flex items-start justify-between gap-3">
            <div>
              <h2 className="text-[15px] font-medium">
                {picked.date} · {picked.week}
                {picked.jieqi && <span className="ht-tag ml-2">{picked.jieqi}</span>}
                {(picked.festivals || []).map((f) => (
                  <span key={f} className="ht-tag ml-1.5">
                    {f}
                  </span>
                ))}
              </h2>
              <p className="ht-muted mt-1 text-[12px]">
                {picked.ganzhi} · 纳音 {picked.nayin} · {picked.xingzuo}座
              </p>
            </div>
            <button className="ht-btn ht-btn-ghost !px-2" onClick={() => setPicked(null)} title="关闭">
              <X size={14} />
            </button>
          </header>

          <div className="grid gap-3 sm:grid-cols-2">
            <div className="rounded-lg border border-border/50 p-3">
              <div className="mb-1.5 text-[12px] font-medium text-emerald-600 dark:text-emerald-400">
                宜
              </div>
              <div className="flex flex-wrap gap-1.5">
                {(picked.yi || []).length ? (
                  picked.yi.map((t) => (
                    <span key={t} className="ht-tag">
                      {t}
                    </span>
                  ))
                ) : (
                  <span className="ht-muted text-[12px]">诸事不宜</span>
                )}
              </div>
            </div>
            <div className="rounded-lg border border-border/50 p-3">
              <div className="mb-1.5 text-[12px] font-medium text-red-600 dark:text-red-400">忌</div>
              <div className="flex flex-wrap gap-1.5">
                {(picked.ji || []).length ? (
                  picked.ji.map((t) => (
                    <span key={t} className="ht-tag">
                      {t}
                    </span>
                  ))
                ) : (
                  <span className="ht-muted text-[12px]">无</span>
                )}
              </div>
            </div>
          </div>

          <dl className="mt-3 grid gap-x-6 gap-y-2 text-[12px] sm:grid-cols-2">
            {[
              ['冲煞', `冲 ${picked.chong} · 煞 ${picked.sha}`],
              ['财神 / 喜神 / 福神', `${picked.cai} / ${picked.xi} / ${picked.fu}`],
              ['值日天神', `${picked.tianshen}（${picked.tianshen_luck}）`],
              ['建星 / 二十八宿', `${picked.zhixing} · ${picked.xiu}宿（${picked.xiu_luck}）`],
              ['九星 / 物候', `${picked.nine_star} · ${picked.wuhou}`],
            ].map(([k, v]) => (
              <div key={k} className="flex gap-2 border-b border-border/30 pb-1.5">
                <dt className="shrink-0 text-muted-foreground">{k}</dt>
                <dd className={cn(k === '值日天神' && luckClass(picked.tianshen_luck))}>{v}</dd>
              </div>
            ))}
          </dl>

          <div className="mt-3">
            <div className="mb-1.5 text-[12px] font-medium">吉时（{picked.ji_shi?.length || 0} 个时辰）</div>
            <div className="flex flex-wrap gap-1.5">
              {(picked.ji_shi || []).map((z) => (
                <span key={z} className="ht-tag">
                  {z}时 {SHICHEN[z] || ''}
                </span>
              ))}
              {!picked.ji_shi?.length && <span className="ht-muted text-[12px]">当日无标注吉时</span>}
            </div>
          </div>

          <details className="mt-3 border-t border-border/40 pt-3">
            <summary className="cursor-pointer text-[12px] text-primary hover:underline">
              展开日课全文（吉神凶煞 · 彭祖百忌 · 时辰宜忌）
            </summary>
            <p className="mt-2 whitespace-pre-wrap text-[12.5px] leading-relaxed text-foreground/85">
              {picked.body}
            </p>
            <p className="ht-muted mt-2 text-[10px]">
              {picked.source} · {picked.license}
            </p>
          </details>
        </section>
      )}

      {!picked && !loading && !error && (
        <section className="ht-card p-8 text-center">
          <CalendarDays size={26} className="mx-auto mb-2 text-muted-foreground/40" strokeWidth={1.5} />
          <p className="ht-muted">
            {pickLoading ? '加载中…' : '点上面任一天，查看这一天的完整日课'}
          </p>
        </section>
      )}

      <p className="ht-muted mt-4 text-[11px] leading-relaxed">
        日课数据来自 6tail/lunar-python（MIT）的历法计算，属传统民俗内容，仅供择日参考与学习，
        不构成任何决策依据。
      </p>
    </div>
  )
}
