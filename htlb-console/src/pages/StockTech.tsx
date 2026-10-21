import { useCallback, useEffect, useState } from 'react'
import { useSearchParams } from 'react-router-dom'
import { LineChart, RefreshCw } from 'lucide-react'
import { api } from '../api'
import { cn } from '../lib/utils'
import { normalizeStockCode, type Indicator, type KRow } from '../lib/stock'

/**
 * 技术面研判页（/stock/tech）
 *
 * 遵循项目「确定性测算」分层：MA/MACD/RSI/KDJ/BOLL 全部由本地 Python
 * 服务按公式计算（同一输入必得同一结果），本页不调用任何大模型。
 * K 线图为纯 SVG 绘制（红涨绿跌，A 股口径），零图表依赖。
 */

type IndResp = { code: string; kline: KRow[]; indicators: Indicator }

function SigCard({ s }: { s: { name: string; state: string; note: string } }) {
  const tone =
    /金叉|多头|超卖/.test(s.state)
      ? 'border-red-500/30 bg-red-500/5 text-red-600 dark:text-red-400'
      : /死叉|空头|超买/.test(s.state)
        ? 'border-emerald-500/30 bg-emerald-500/5 text-emerald-600 dark:text-emerald-400'
        : 'border-border/50 bg-black/[0.02] dark:bg-white/[0.03] text-muted-foreground'
  return (
    <div className={cn('rounded-lg border px-3 py-2.5', tone)}>
      <div className="flex items-baseline gap-2">
        <span className="text-[11px] font-medium opacity-70">{s.name}</span>
        <span className="text-sm font-semibold">{s.state}</span>
      </div>
      <div className="mt-1 text-[11px] leading-relaxed opacity-80">{s.note}</div>
    </div>
  )
}

/** 纯 SVG 蜡烛图 + MA5/MA20 叠加 */
function KlineChart({ rows, ma }: { rows: KRow[]; ma: Indicator['ma'] }) {
  const W = 760
  const H = 300
  const PAD_L = 8
  const PAD_R = 56
  const view = rows.slice(-60)
  if (view.length === 0) return null
  const hi = Math.max(...view.map((r) => r.high), ma.ma20 ?? -Infinity)
  const lo = Math.min(...view.map((r) => r.low), ma.ma20 ?? Infinity)
  const span = hi - lo || 1
  const y = (v: number) => 12 + (hi - v) / span * (H - 40)
  const step = (W - PAD_L - PAD_R) / view.length
  const bw = Math.max(2.5, step * 0.55)

  const maLine = (get: (r: KRow, i: number) => number | null) => {
    const pts: string[] = []
    view.forEach((r, i) => {
      const v = get(r, i)
      if (v !== null) pts.push(`${PAD_L + step * i + step / 2},${y(v)}`)
    })
    return pts.join(' ')
  }

  return (
    <svg viewBox={`0 0 ${W} ${H}`} className="w-full" role="img" aria-label="日K线图">
      {/* 价格网格 */}
      {[0, 0.25, 0.5, 0.75, 1].map((t) => {
        const v = lo + span * t
        return (
          <g key={t}>
            <line x1={PAD_L} x2={W - PAD_R} y1={y(v)} y2={y(v)} stroke="currentColor" strokeOpacity={0.08} />
            <text x={W - PAD_R + 6} y={y(v) + 3.5} fontSize={10} fill="currentColor" fillOpacity={0.45}>
              {v.toFixed(2)}
            </text>
          </g>
        )
      })}
      {/* 蜡烛：红涨绿跌 */}
      {view.map((r, i) => {
        const up = r.close >= r.open
        const c = up ? '#dc2626' : '#16a34a'
        const cx = PAD_L + step * i + step / 2
        const top = y(Math.max(r.open, r.close))
        const bot = y(Math.min(r.open, r.close))
        return (
          <g key={r.date}>
            <line x1={cx} x2={cx} y1={y(r.high)} y2={y(r.low)} stroke={c} strokeWidth={1} />
            <rect x={cx - bw / 2} y={top} width={bw} height={Math.max(1, bot - top)} fill={up ? c : c} fillOpacity={up ? 1 : 0.85} rx={0.5} />
          </g>
        )
      })}
      {/* MA 均线 */}
      <polyline points={maLine((_, i) => maVal(view, i, 5))} fill="none" stroke="#f59e0b" strokeWidth={1.4} />
      <polyline points={maLine((_, i) => maVal(view, i, 20))} fill="none" stroke="#3b82f6" strokeWidth={1.4} />
      {/* 日期刻度 */}
      {view.map((r, i) =>
        i % 12 === 0 ? (
          <text key={r.date} x={PAD_L + step * i + step / 2} y={H - 6} fontSize={9.5} fill="currentColor" fillOpacity={0.45} textAnchor="middle">
            {r.date.slice(5)}
          </text>
        ) : null,
      )}
    </svg>
  )
}

/** MA 序列回推：由前端用收盘序列现场重算历史均线，确定性、可复现 */
function maVal(view: KRow[], i: number, n: number): number | null {
  if (i < n - 1) return null
  let sum = 0
  for (let k = i - n + 1; k <= i; k++) sum += view[k].close
  return sum / n
}

export default function StockTech() {
  const [params, setParams] = useSearchParams()
  const [codeInput, setCodeInput] = useState(params.get('code') ?? '')
  const [data, setData] = useState<IndResp | null>(null)
  const [loading, setLoading] = useState(false)
  const [err, setErr] = useState('')

  const load = useCallback(async (c: string) => {
    if (!c) return
    setLoading(true)
    setErr('')
    try {
      const resp = (await api('/api/htlb/stock/indicators', { code: c, days: 120 })) as IndResp | null
      if (!resp?.indicators) throw new Error('服务未返回指标数据')
      setData(resp)
    } catch (e) {
      setData(null)
      setErr(e instanceof Error ? e.message : String(e))
    } finally {
      setLoading(false)
    }
  }, [])

  useEffect(() => {
    const c = normalizeStockCode(params.get('code') ?? '')
    if (c) {
      setCodeInput(c)
      load(c)
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [params])

  const submit = () => {
    const c = normalizeStockCode(codeInput)
    if (!c) {
      setErr('无法识别的代码：请输入 6 位数字')
      return
    }
    setParams({ code: c })
    load(c)
  }

  const ind = data?.indicators

  return (
    <div className="mx-auto max-w-4xl px-4 py-6">
      <div className="mb-4">
        <h1 className="flex items-center gap-2 text-lg font-semibold">
          <LineChart className="h-5 w-5 text-primary" /> 技术面研判
        </h1>
        <p className="mt-1 text-xs text-muted-foreground">
          MA / MACD / RSI / KDJ / BOLL 均为确定性计算（同一输入必得同一结果，不调大模型）；仅作参考，不构成投资建议。
        </p>
      </div>

      <div className="mb-4 flex items-center gap-2">
        <input
          value={codeInput}
          onChange={(e) => setCodeInput(e.target.value)}
          onKeyDown={(e) => e.key === 'Enter' && submit()}
          placeholder="股票代码，如 600519"
          className="h-9 w-52 rounded-md border border-border/60 bg-card px-3 text-sm outline-none placeholder:text-muted-foreground/60 focus:ring-1 focus:ring-primary/40"
        />
        <button
          onClick={submit}
          disabled={loading}
          className="flex h-9 items-center gap-1.5 rounded-md bg-primary px-3.5 text-sm font-medium text-primary-foreground transition-opacity hover:opacity-90 disabled:opacity-50"
        >
          <RefreshCw className={cn('h-3.5 w-3.5', loading && 'animate-spin')} /> 计算
        </button>
      </div>

      {err && (
        <div className="mb-4 rounded-md border border-red-500/30 bg-red-500/5 px-3 py-2 text-xs text-red-600 dark:text-red-400">
          {err}
        </div>
      )}

      {ind && data && (
        <div className="flex flex-col gap-4">
          {/* 摘要 */}
          <div className="flex flex-wrap items-baseline gap-x-4 gap-y-1 rounded-xl border border-border/50 bg-card px-4 py-3">
            <span className="text-sm font-semibold">{data.code}</span>
            <span className="font-mono text-xl tabular-nums">{ind.close.toFixed(2)}</span>
            <span className="text-xs text-muted-foreground">截至 {ind.last_date}</span>
            <span className="ml-auto text-[11px] text-muted-foreground">近 60 日 K 线 · MA5 橙 / MA20 蓝</span>
          </div>

          {/* K 线图 */}
          <div className="rounded-xl border border-border/50 bg-card p-3 text-foreground">
            <KlineChart rows={data.kline ?? []} ma={ind.ma} />
          </div>

          {/* 指标数值 */}
          <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
            {[
              { label: 'MA5 / MA10', v: `${ind.ma.ma5?.toFixed(2) ?? '--'} / ${ind.ma.ma10?.toFixed(2) ?? '--'}` },
              { label: 'MA20 / MA60', v: `${ind.ma.ma20?.toFixed(2) ?? '--'} / ${ind.ma.ma60?.toFixed(2) ?? '--'}` },
              { label: 'MACD DIF / DEA', v: `${ind.macd.dif?.toFixed(2) ?? '--'} / ${ind.macd.dea?.toFixed(2) ?? '--'}` },
              { label: 'MACD 柱', v: ind.macd.hist?.toFixed(2) ?? '--' },
              { label: 'RSI14', v: ind.rsi.rsi14?.toFixed(1) ?? '--' },
              { label: 'KDJ K / D / J', v: `${ind.kdj.k?.toFixed(1) ?? '--'} / ${ind.kdj.d?.toFixed(1) ?? '--'} / ${ind.kdj.j?.toFixed(1) ?? '--'}` },
              { label: 'BOLL 上 / 中 / 下', v: `${ind.boll.up?.toFixed(2) ?? '--'} / ${ind.boll.mid?.toFixed(2) ?? '--'} / ${ind.boll.low?.toFixed(2) ?? '--'}` },
              { label: '收盘价', v: ind.close.toFixed(2) },
            ].map((it) => (
              <div key={it.label} className="rounded-lg border border-border/50 bg-card px-3 py-2.5">
                <div className="text-[11px] text-muted-foreground">{it.label}</div>
                <div className="mt-0.5 font-mono text-sm tabular-nums">{it.v}</div>
              </div>
            ))}
          </div>

          {/* 信号解读 */}
          <div>
            <div className="mb-2 text-sm font-medium">信号解读</div>
            <div className="grid gap-2 sm:grid-cols-2">
              {ind.signals.map((s) => (
                <SigCard key={s.name} s={s} />
              ))}
            </div>
          </div>
        </div>
      )}
    </div>
  )
}
