import { useCallback, useEffect, useRef, useState } from 'react'
import { Bot, Brain, ChevronDown, History, Play, RefreshCw, Sparkles } from 'lucide-react'
import { api, postApi } from '../api'
import { cn } from '../lib/utils'
import { fmtPct, pctColor } from '../lib/stock'

/**
 * AI 选股 Agent 页（/stock/agent）
 *
 * 无人值守选股：Python 侧调度线程在交易时段每 30 分钟自动运行一轮，
 * 也可在此手动触发。两阶段漏斗：
 *   阶段一 量化初筛（确定性，不调模型）：新浪成交额热门池 → 日 K 指标
 *           打分（均线/MACD/RSI/KDJ/BOLL/涨跌/换手/主力资金）→ Top 10；
 *   阶段二 LLM 独立思考：对头部候选做多角色推演（技术面→资金情绪→
 *           多空→风控），产出评分/趋势/一句话结论。
 * 结果落盘 datasets/stock_agent/，本页只读结果与状态，绝不触发抓取。
 */

type AgentProgress = { stage?: string; done?: number; total?: number; note?: string }

type AgentStatus = {
  enabled?: boolean
  running?: boolean
  trigger?: string | null
  started_at?: string | null
  progress?: AgentProgress
  last_run?: { run_id?: string; trigger?: string; finished_at?: string; duration_sec?: number; picks?: number; top?: string[] } | null
  last_error?: string | null
  runs?: number
  next_run_at?: string | null
  in_trading_hours?: boolean
  interval_min?: number
  params?: { pages?: number; screen?: number; picks?: number; llm_top?: number }
  llm?: { ollama?: boolean; model_ready?: boolean; model?: string }
}

type Pick = {
  code: string
  name: string
  price?: number
  change_pct?: number
  turnover_pct?: number
  amount_wan?: number
  quant_score?: number
  tags?: string[]
  signals?: Array<{ name: string; state: string; note: string }>
  llm?: { score?: number | null; trend?: string | null; conclusion?: string | null; report?: string } | null
  llm_error?: string
}

type AgentRun = {
  run_id?: string
  trigger?: string
  started_at?: string
  finished_at?: string
  duration_sec?: number
  pool_size?: number
  screened?: number
  market?: Array<{ code: string; name: string; price?: number; change_pct?: number }>
  picks?: Pick[]
  disclaimer?: string
}

type HistoryItem = {
  run_id?: string
  trigger?: string
  finished_at?: string
  duration_sec?: number
  pool_size?: number
  screened?: number
  picks?: string[]
}

type RollingStat = { n?: number; win_rate?: number; avg_excess?: number | null }

type LearningStatus = {
  decisions?: number
  backfilled?: number
  unfilled?: number
  na?: number
  coverage?: number
  rolling?: { '20'?: RollingStat | null; '60'?: RollingStat | null }
  rolling_by_ver?: { '20'?: Record<string, RollingStat> | null; '60'?: Record<string, RollingStat> | null }
  memory?: Record<string, number>
  reflections?: number
  recent_reflections?: Array<{ ts?: string; scope?: string; statement?: string; hit?: number; miss?: number; weight?: number }>
  tag_weights?: Record<string, number>
  strategy_ver?: string
  last_note?: string | null
}

const STAGE_LABEL: Record<string, string> = {
  idle: '空闲',
  pool: '拉取热门池',
  screen: '量化初筛',
  llm: 'LLM 多角色推演',
  save: '结果落盘',
}

function trendBadge(t?: string | null) {
  if (t === '偏多') return 'bg-red-500/10 text-red-600 dark:text-red-400 border-red-500/30'
  if (t === '偏空') return 'bg-emerald-500/10 text-emerald-600 dark:text-emerald-400 border-emerald-500/30'
  if (t === '震荡') return 'bg-amber-500/10 text-amber-600 dark:text-amber-400 border-amber-500/30'
  return 'bg-muted text-muted-foreground border-border'
}

/** 学习看板指标小卡 */
function LearnMetric({ label, value, sub }: { label: string; value: string; sub: string }) {
  return (
    <div className="rounded-lg border bg-background/40 px-2.5 py-2">
      <div className="text-[11px] text-muted-foreground">{label}</div>
      <div className="mt-0.5 text-sm font-semibold">{value}</div>
      <div className="mt-0.5 truncate text-[10px] text-muted-foreground">{sub}</div>
    </div>
  )
}

export default function StockAgent() {
  const [status, setStatus] = useState<AgentStatus | null>(null)
  const [latest, setLatest] = useState<AgentRun | null>(null)
  const [history, setHistory] = useState<HistoryItem[]>([])
  const [learning, setLearning] = useState<LearningStatus | null>(null)
  const [err, setErr] = useState('')
  const [noResult, setNoResult] = useState(false)
  const [starting, setStarting] = useState(false)
  const [expanded, setExpanded] = useState<string | null>(null)
  const pollRef = useRef<number | null>(null)

  const loadStatus = useCallback(async () => {
    try {
      const s = (await api('/api/htlb/stock/agent/status')) as AgentStatus | null
      setStatus(s)
      return s
    } catch (e) {
      setErr(e instanceof Error ? e.message : String(e))
      return null
    }
  }, [])

  const loadLatest = useCallback(async () => {
    try {
      const r = (await api('/api/htlb/stock/agent/latest')) as AgentRun | null
      setLatest(r)
      setNoResult(false)
    } catch {
      setLatest(null)
      setNoResult(true)
    }
  }, [])

  const loadHistory = useCallback(async () => {
    try {
      const h = (await api('/api/htlb/stock/agent/history?limit=15')) as { items?: HistoryItem[] } | null
      setHistory(h?.items ?? [])
    } catch {
      setHistory([])
    }
  }, [])

  const loadLearning = useCallback(async () => {
    try {
      const l = (await api('/api/htlb/stock/agent/learning')) as LearningStatus | null
      setLearning(l)
    } catch {
      setLearning(null)
    }
  }, [])

  // 运行中每 3s 轮询进度；停下后自动刷新结果
  useEffect(() => {
    const tick = async () => {
      const s = await loadStatus()
      if (s?.running) {
        pollRef.current = window.setTimeout(tick, 3000)
      } else {
        await Promise.all([loadLatest(), loadHistory(), loadLearning()])
      }
    }
    tick()
    return () => {
      if (pollRef.current) window.clearTimeout(pollRef.current)
    }
  }, [loadStatus, loadLatest, loadHistory, loadLearning])

  const startRun = async () => {
    setStarting(true)
    setErr('')
    try {
      await postApi('/api/htlb/stock/agent/run', {})
      await loadStatus()
      // 触发后轮询交给 useEffect 的 tick 接力：手动补一轮
      const s = await loadStatus()
      if (s?.running) {
        const loop = async () => {
          const cur = await loadStatus()
          if (cur?.running) {
            pollRef.current = window.setTimeout(loop, 3000)
          } else {
            await Promise.all([loadLatest(), loadHistory(), loadLearning()])
          }
        }
        pollRef.current = window.setTimeout(loop, 3000)
      }
    } catch (e) {
      setErr(e instanceof Error ? e.message : String(e))
    } finally {
      setStarting(false)
    }
  }

  const running = !!status?.running
  const prog = status?.progress
  const pct = prog && prog.total ? Math.round(((prog.done ?? 0) / prog.total) * 100) : 0
  const picks = latest?.picks ?? []

  return (
    <div className="mx-auto max-w-5xl space-y-5 p-4 md:p-6">
      {/* 头部 */}
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <h1 className="flex items-center gap-2 text-xl font-semibold">
            <Sparkles className="h-5 w-5 text-amber-500" />
            AI 选股 Agent
          </h1>
          <p className="mt-1 text-xs text-muted-foreground">
            无人值守：交易时段每 {status?.interval_min ?? 30} 分钟自动运行一轮；量化初筛（确定性）→ LLM 多角色精选（独立思考）。
            仅供研究参考，不构成投资建议。
          </p>
        </div>
        <button
          onClick={startRun}
          disabled={running || starting || status?.enabled === false}
          className={cn(
            'flex items-center gap-1.5 rounded-lg px-4 py-2 text-sm font-medium text-white transition',
            running || starting ? 'bg-muted-foreground/50' : 'bg-emerald-600 hover:bg-emerald-700'
          )}
        >
          {running ? <RefreshCw className="h-4 w-4 animate-spin" /> : <Play className="h-4 w-4" />}
          {running ? '运行中…' : starting ? '启动中…' : '立即运行'}
        </button>
      </div>

      {err && <div className="rounded-lg border border-destructive/40 bg-destructive/10 px-3 py-2 text-sm text-destructive">{err}</div>}
      {status?.last_error && (
        <div className="rounded-lg border border-amber-500/40 bg-amber-500/10 px-3 py-2 text-xs text-amber-700 dark:text-amber-300">
          上一轮运行出错：{status.last_error}
        </div>
      )}

      {/* 状态区 */}
      <div className="grid gap-3 md:grid-cols-4">
        <div className="rounded-xl border bg-card p-3">
          <div className="text-xs text-muted-foreground">调度状态</div>
          <div className="mt-1 flex items-center gap-2 text-sm font-medium">
            <span className={cn('h-2 w-2 rounded-full', running ? 'bg-emerald-500 animate-pulse' : 'bg-muted-foreground/40')} />
            {running ? `运行中（${status?.trigger === 'auto' ? '自动' : '手动'}）` : status?.in_trading_hours ? '空闲 · 交易时段' : '空闲 · 非交易时段'}
          </div>
          <div className="mt-1 text-xs text-muted-foreground">已运行 {status?.runs ?? 0} 轮 · 每 {status?.interval_min ?? 30} 分钟</div>
        </div>
        <div className="rounded-xl border bg-card p-3">
          <div className="text-xs text-muted-foreground">当前进度</div>
          {running && prog ? (
            <>
              <div className="mt-1 text-sm font-medium">
                {STAGE_LABEL[prog.stage ?? ''] ?? prog.stage} {prog.total ? `${prog.done}/${prog.total}` : ''}
              </div>
              <div className="mt-1.5 h-1.5 overflow-hidden rounded-full bg-muted">
                <div className="h-full rounded-full bg-emerald-500 transition-all" style={{ width: `${pct}%` }} />
              </div>
              <div className="mt-1 truncate text-xs text-muted-foreground">{prog.note}</div>
            </>
          ) : (
            <div className="mt-1 text-sm text-muted-foreground">—</div>
          )}
        </div>
        <div className="rounded-xl border bg-card p-3">
          <div className="text-xs text-muted-foreground">上次运行</div>
          {status?.last_run ? (
            <>
              <div className="mt-1 text-sm font-medium">{status.last_run.finished_at}</div>
              <div className="mt-1 truncate text-xs text-muted-foreground">
                耗时 {status.last_run.duration_sec}s · Top：{(status.last_run.top ?? []).join(' / ')}
              </div>
            </>
          ) : (
            <div className="mt-1 text-sm text-muted-foreground">尚未运行</div>
          )}
        </div>
        <div className="rounded-xl border bg-card p-3">
          <div className="text-xs text-muted-foreground">LLM 引擎</div>
          <div className="mt-1 text-sm font-medium">
            {status?.llm?.ollama ? (status.llm.model_ready ? '已就绪' : '模型未拉取') : '离线'}
          </div>
          <div className="mt-1 text-xs text-muted-foreground">
            {status?.next_run_at ? `下次自动：${status.next_run_at.slice(11)}` : '下次自动：交易时段内'}
          </div>
        </div>
      </div>

      {/* 学习看板：决策留痕 → 收益回填 → 反思进化权重 */}
      <div className="rounded-xl border bg-card">
        <div className="flex items-center gap-2 border-b px-4 py-2.5 text-sm font-medium">
          <Brain className="h-4 w-4 text-violet-500" />
          学习看板
          {learning?.strategy_ver && (
            <span className="ml-auto rounded bg-muted px-1.5 py-0.5 font-mono text-[11px] text-muted-foreground">
              策略 {learning.strategy_ver}
            </span>
          )}
        </div>
        <div className="space-y-2.5 px-4 py-3">
          {!learning || (learning.decisions ?? 0) === 0 ? (
            <div className="text-xs text-muted-foreground">
              暂无决策数据：每轮选股自动留痕，T+5 个交易日后回填真实收益与超额，
              反思层据此给低胜率 tag 降权（封顶 -2）、高胜率加权（封顶 +2）。
            </div>
          ) : (
            <>
              <div className="grid grid-cols-2 gap-2 md:grid-cols-4">
                <LearnMetric
                  label="累计决策"
                  value={String(learning.decisions ?? 0)}
                  sub={`已回填 ${learning.backfilled ?? 0} · 覆盖 ${Math.round((learning.coverage ?? 0) * 100)}%`}
                />
                <LearnMetric
                  label="近 20 笔胜率"
                  value={learning.rolling?.['20'] ? `${((learning.rolling['20'].win_rate ?? 0) * 100).toFixed(1)}%` : '—'}
                  sub={learning.rolling?.['20'] ? `样本 ${learning.rolling['20'].n ?? 0} 笔` : '待回填成熟'}
                />
                <LearnMetric
                  label="近 20 笔平均超额"
                  value={learning.rolling?.['20']?.avg_excess != null ? fmtPct(learning.rolling['20']!.avg_excess! * 100) : '—'}
                  sub="相对上证 · 5 个交易日"
                />
                <LearnMetric
                  label="反思 / 记忆"
                  value={`${learning.reflections ?? 0} 条 / ${Object.values(learning.memory ?? {}).reduce((a, b) => a + b, 0)}`}
                  sub="反思驱动权重进化"
                />
              </div>
              {/* 分策略版本胜率：评估带权重版本是否优于基线，回滚决策的依据 */}
              {learning.rolling_by_ver?.['20'] && Object.keys(learning.rolling_by_ver['20']).length > 0 && (
                <div className="flex flex-wrap gap-x-3 gap-y-1 text-[11px] text-muted-foreground">
                  <span className="font-medium text-foreground/70">分版本近20笔</span>
                  {Object.entries(learning.rolling_by_ver['20']).map(([ver, s]) => (
                    <span key={ver}>
                      <span className="font-mono">{ver}</span>{' '}
                      <span className={pctColor((s.win_rate ?? 0) - 0.5)}>
                        {((s.win_rate ?? 0) * 100).toFixed(1)}%
                      </span>
                      {s.avg_excess != null && (
                        <span className={pctColor(s.avg_excess)}> / 超额 {fmtPct(s.avg_excess * 100)}</span>
                      )}
                      <span> · n={s.n ?? 0}</span>
                    </span>
                  ))}
                </div>
              )}
              {Object.entries(learning.tag_weights ?? {}).length > 0 && (
                <div className="flex flex-wrap gap-1">
                  {Object.entries(learning.tag_weights ?? {}).map(([t, w]) => (
                    <span
                      key={t}
                      className={cn(
                        'rounded px-1.5 py-0.5 text-[11px] font-medium',
                        w < 0
                          ? 'bg-amber-500/10 text-amber-700 dark:text-amber-400'
                          : 'bg-emerald-500/10 text-emerald-700 dark:text-emerald-400',
                      )}
                    >
                      {t} {w > 0 ? `+${w}` : w}
                    </span>
                  ))}
                </div>
              )}
              {(learning.recent_reflections ?? []).slice(0, 5).map((r, i) => (
                <div key={i} className="rounded-lg border px-2.5 py-1.5 text-xs">
                  <span
                    className={cn(
                      'font-medium',
                      (r.weight ?? 0) < 0
                        ? 'text-amber-700 dark:text-amber-400'
                        : 'text-emerald-700 dark:text-emerald-400',
                    )}
                  >
                    {(r.weight ?? 0) > 0 ? `+${r.weight}` : r.weight}
                  </span>
                  <span className="ml-1.5">{r.statement}</span>
                  <span className="ml-1.5 text-muted-foreground">
                    （盈 {r.hit} / 亏 {r.miss}）
                  </span>
                </div>
              ))}
            </>
          )}
          {learning?.last_note && (
            <div className="text-[11px] text-amber-600 dark:text-amber-400">记忆库备注：{learning.last_note}</div>
          )}
        </div>
      </div>

      {/* 大盘环境 */}
      {latest?.market && latest.market.length > 0 && (
        <div className="flex flex-wrap gap-2">
          {latest.market.map((m) => (
            <span key={m.code} className="rounded-full border bg-card px-3 py-1 text-xs">
              {m.name} <span className={cn('font-medium', pctColor(m.change_pct))}>{fmtPct(m.change_pct)}</span>
            </span>
          ))}
          <span className="rounded-full bg-muted px-3 py-1 text-xs text-muted-foreground">
            本轮池 {latest.pool_size} · 初筛 {latest.screened} · {latest.finished_at}
          </span>
        </div>
      )}

      {/* 推荐列表 */}
      {noResult && !running && (
        <div className="rounded-xl border border-dashed p-8 text-center text-sm text-muted-foreground">
          还没有运行结果。点右上角「立即运行」，或等待交易时段自动调度。
        </div>
      )}
      <div className="space-y-3">
        {picks.map((p, i) => {
          const open = expanded === p.code
          return (
            <div key={p.code} className="overflow-hidden rounded-xl border bg-card">
              <button
                className="flex w-full flex-wrap items-center gap-x-4 gap-y-2 px-4 py-3 text-left hover:bg-muted/40"
                onClick={() => setExpanded(open ? null : p.code)}
              >
                <span
                  className={cn(
                    'flex h-7 w-7 shrink-0 items-center justify-center rounded-full text-xs font-bold',
                    i < 3 ? 'bg-amber-500/15 text-amber-600 dark:text-amber-400' : 'bg-muted text-muted-foreground'
                  )}
                >
                  {i + 1}
                </span>
                <span className="min-w-[7rem]">
                  <span className="block text-sm font-semibold">{p.name}</span>
                  <span className="block text-xs text-muted-foreground">{p.code}</span>
                </span>
                <span className="min-w-[5.5rem] text-sm">
                  {p.price?.toFixed(2)}
                  <span className={cn('ml-1.5 text-xs font-medium', pctColor(p.change_pct))}>{fmtPct(p.change_pct)}</span>
                </span>
                <span className="rounded-md bg-sky-500/10 px-2 py-0.5 text-xs font-medium text-sky-600 dark:text-sky-400">
                  量化 {p.quant_score} 分
                </span>
                {p.llm?.score != null && (
                  <span className="rounded-md bg-violet-500/10 px-2 py-0.5 text-xs font-medium text-violet-600 dark:text-violet-400">
                    AI {p.llm.score}/100
                  </span>
                )}
                {p.llm?.trend && (
                  <span className={cn('rounded-md border px-2 py-0.5 text-xs font-medium', trendBadge(p.llm.trend))}>
                    {p.llm.trend}
                  </span>
                )}
                <span className="flex min-w-0 flex-1 flex-wrap gap-1">
                  {(p.tags ?? []).slice(0, 4).map((t) => (
                    <span key={t} className="rounded bg-muted px-1.5 py-0.5 text-[11px] text-muted-foreground">{t}</span>
                  ))}
                </span>
                <ChevronDown className={cn('h-4 w-4 shrink-0 text-muted-foreground transition-transform', open && 'rotate-180')} />
              </button>
              {open && (
                <div className="space-y-3 border-t px-4 py-3">
                  {p.llm?.conclusion && (
                    <div className="rounded-lg bg-amber-500/10 px-3 py-2 text-sm text-amber-700 dark:text-amber-300">
                      一句话结论：{p.llm.conclusion}
                    </div>
                  )}
                  {p.llm?.report ? (
                    <pre className="max-h-96 overflow-auto whitespace-pre-wrap rounded-lg bg-muted/50 p-3 text-xs leading-relaxed">{p.llm.report}</pre>
                  ) : (
                    <div className="text-xs text-muted-foreground">
                      {p.llm_error ? `LLM 推演失败：${p.llm_error}` : '本只未进入 LLM 精选（仅量化评分靠前之外），展示确定性信号：'}
                    </div>
                  )}
                  <div className="grid gap-1.5 md:grid-cols-2">
                    {(p.signals ?? []).map((s) => (
                      <div key={s.name} className="rounded-lg border px-2.5 py-1.5 text-xs">
                        <span className="font-medium">{s.name} · {s.state}</span>
                        <span className="ml-1.5 text-muted-foreground">{s.note}</span>
                      </div>
                    ))}
                  </div>
                </div>
              )}
            </div>
          )
        })}
      </div>

      {/* 历史运行 */}
      {history.length > 0 && (
        <div className="rounded-xl border bg-card">
          <div className="flex items-center gap-2 border-b px-4 py-2.5 text-sm font-medium">
            <History className="h-4 w-4 text-muted-foreground" />
            历史运行
          </div>
          <div className="divide-y">
            {history.map((h) => (
              <div key={h.run_id} className="flex flex-wrap items-center gap-x-4 gap-y-1 px-4 py-2 text-xs">
                <span className="font-medium">{h.finished_at}</span>
                <span className="rounded bg-muted px-1.5 py-0.5 text-muted-foreground">{h.trigger === 'auto' ? '自动' : '手动'}</span>
                <span className="text-muted-foreground">池 {h.pool_size} · 筛 {h.screened} · 耗时 {h.duration_sec}s</span>
                <span className="min-w-0 flex-1 truncate text-muted-foreground">{(h.picks ?? []).join(' / ')}</span>
              </div>
            ))}
          </div>
        </div>
      )}

      <div className="flex items-center gap-1.5 text-xs text-muted-foreground">
        <Bot className="h-3.5 w-3.5" />
        {latest?.disclaimer ?? 'AI 自动研判结果，仅供研究参考，不构成投资建议。'}
      </div>
    </div>
  )
}
