import { useCallback, useEffect, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { Eye, Plus, RefreshCw, Trash2, X } from 'lucide-react'
import { api } from '../api'
import { cn } from '../lib/utils'
import {
  QUICK_PICKS,
  fmtPct,
  loadWatch,
  normalizeStockCode,
  pctColor,
  saveWatch,
  type Quote,
  type WatchItem,
} from '../lib/stock'

/**
 * 自选股页（/stock/watch）
 *
 * 股票池管理 + 实时行情快照。行情来自后端 /api/htlb/stock/quote
 * （薄代理 → 本地 Python stock_server → 腾讯免费行情接口，实时爬取）。
 * 自选股清单持久化在 localStorage（htlb_stock_watch_v1），与聊天线程同模式。
 * 本页只展示爬取数据，不做任何研判。
 */

export default function StockWatch() {
  const navigate = useNavigate()
  const [watch, setWatch] = useState<WatchItem[]>(() => loadWatch())
  const [quotes, setQuotes] = useState<Record<string, Quote>>({})
  const [input, setInput] = useState('')
  const [loading, setLoading] = useState(false)
  const [err, setErr] = useState('')
  const [updatedAt, setUpdatedAt] = useState('')

  const persist = (items: WatchItem[]) => {
    setWatch(items)
    saveWatch(items)
  }

  const refresh = useCallback(async (items: WatchItem[]) => {
    if (items.length === 0) {
      setQuotes({})
      return
    }
    setLoading(true)
    setErr('')
    try {
      const data = (await api('/api/htlb/stock/quote', {
        codes: items.map((i) => i.code).join(','),
      })) as { items?: Quote[] } | null
      const map: Record<string, Quote> = {}
      for (const q of data?.items ?? []) map[q.code] = q
      setQuotes(map)
      setUpdatedAt(new Date().toLocaleTimeString('zh-CN', { hour12: false }))
    } catch (e) {
      setErr(e instanceof Error ? e.message : String(e))
    } finally {
      setLoading(false)
    }
  }, [])

  useEffect(() => {
    refresh(watch)
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [])

  const add = (raw: string) => {
    const code = normalizeStockCode(raw)
    if (!code) {
      setErr('无法识别的代码：请输入 6 位数字（沪 6 开头 / 深 0、3 开头）')
      return
    }
    if (watch.some((w) => w.code === code)) {
      setErr(`${code} 已在自选股中`)
      return
    }
    setErr('')
    const next = [...watch, { code, name: '' }]
    persist(next)
    refresh(next)
    setInput('')
  }

  const remove = (code: string) => {
    const next = watch.filter((w) => w.code !== code)
    persist(next)
    if (next.length === 0) setQuotes({})
  }

  /** 行情返回后回填名称，同步进自选股清单 */
  useEffect(() => {
    const missing = watch.filter((w) => !w.name && quotes[w.code]?.name)
    if (missing.length > 0) {
      persist(
        watch.map((w) => ({ ...w, name: w.name || quotes[w.code]?.name || '' })),
      )
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [quotes])

  return (
    <div className="mx-auto max-w-4xl px-4 py-6">
      <div className="mb-4 flex items-center justify-between">
        <div>
          <h1 className="flex items-center gap-2 text-lg font-semibold">
            <Eye className="h-5 w-5 text-primary" /> 自选股
          </h1>
          <p className="mt-1 text-xs text-muted-foreground">
            实时行情来自腾讯免费接口（本地 Python 服务爬取）；仅作参考，不构成投资建议。
            {updatedAt && <span className="ml-2">更新于 {updatedAt}</span>}
          </p>
        </div>
        <button
          onClick={() => refresh(watch)}
          disabled={loading}
          className="flex h-8 items-center gap-1.5 rounded-md border border-border/60 bg-card px-3 text-xs text-muted-foreground transition-colors hover:text-foreground disabled:opacity-50"
        >
          <RefreshCw className={cn('h-3.5 w-3.5', loading && 'animate-spin')} /> 刷新
        </button>
      </div>

      {/* 添加行 */}
      <div className="mb-3 flex flex-wrap items-center gap-2">
        <div className="relative">
          <input
            value={input}
            onChange={(e) => setInput(e.target.value)}
            onKeyDown={(e) => e.key === 'Enter' && add(input)}
            placeholder="输入 6 位代码，如 600519"
            className="h-9 w-52 rounded-md border border-border/60 bg-card px-3 pr-8 text-sm outline-none placeholder:text-muted-foreground/60 focus:ring-1 focus:ring-primary/40"
          />
          {input && (
            <button
              onClick={() => setInput('')}
              className="absolute right-2 top-1/2 -translate-y-1/2 text-muted-foreground/60 hover:text-foreground"
              aria-label="清空"
            >
              <X className="h-3.5 w-3.5" />
            </button>
          )}
        </div>
        <button
          onClick={() => add(input)}
          className="flex h-9 items-center gap-1 rounded-md bg-primary px-3 text-sm font-medium text-primary-foreground transition-opacity hover:opacity-90"
        >
          <Plus className="h-4 w-4" /> 添加
        </button>
        <div className="ml-1 flex flex-wrap items-center gap-1.5">
          {QUICK_PICKS.filter((p) => !watch.some((w) => w.code === p.code))
            .slice(0, 4)
            .map((p) => (
              <button
                key={p.code}
                onClick={() => add(p.code)}
                className="h-7 rounded-full border border-border/50 px-2.5 text-[11px] text-muted-foreground transition-colors hover:border-primary/40 hover:text-foreground"
              >
                + {p.name || p.code}
              </button>
            ))}
        </div>
      </div>

      {err && (
        <div className="mb-3 rounded-md border border-red-500/30 bg-red-500/5 px-3 py-2 text-xs text-red-600 dark:text-red-400">
          {err}
        </div>
      )}

      {/* 行情表 */}
      {watch.length === 0 ? (
        <div className="rounded-xl border border-dashed border-border/60 py-16 text-center text-sm text-muted-foreground">
          还没有自选股。输入代码添加，或点上方快捷股起手。
        </div>
      ) : (
        <div className="overflow-x-auto rounded-xl border border-border/50 bg-card">
          <table className="w-full text-sm">
            <thead>
              <tr className="border-b border-border/50 text-left text-xs text-muted-foreground">
                <th className="px-4 py-2.5 font-medium">名称 / 代码</th>
                <th className="px-3 py-2.5 text-right font-medium">现价</th>
                <th className="px-3 py-2.5 text-right font-medium">涨跌幅</th>
                <th className="px-3 py-2.5 text-right font-medium">换手</th>
                <th className="px-3 py-2.5 text-right font-medium">市盈率</th>
                <th className="px-3 py-2.5 text-right font-medium">总市值(亿)</th>
                <th className="px-4 py-2.5 text-right font-medium">操作</th>
              </tr>
            </thead>
            <tbody>
              {watch.map((w) => {
                const q = quotes[w.code]
                return (
                  <tr key={w.code} className="border-b border-border/30 last:border-0 hover:bg-black/[0.02] dark:hover:bg-white/[0.03]">
                    <td className="px-4 py-3">
                      <div className="font-medium">{q?.name || w.name || '--'}</div>
                      <div className="text-[11px] text-muted-foreground">{w.code}</div>
                    </td>
                    <td className="px-3 py-3 text-right font-mono tabular-nums">
                      {q?.error ? <span className="text-xs text-muted-foreground">无数据</span> : (q?.price ?? '--')}
                    </td>
                    <td className={cn('px-3 py-3 text-right font-mono tabular-nums', pctColor(q?.change_pct))}>
                      {fmtPct(q?.change_pct)}
                    </td>
                    <td className="px-3 py-3 text-right font-mono tabular-nums text-muted-foreground">
                      {q?.turnover_pct !== undefined ? `${q.turnover_pct}%` : '--'}
                    </td>
                    <td className="px-3 py-3 text-right font-mono tabular-nums text-muted-foreground">
                      {q?.pe_ttm ?? '--'}
                    </td>
                    <td className="px-3 py-3 text-right font-mono tabular-nums text-muted-foreground">
                      {q?.total_mv_yi ?? '--'}
                    </td>
                    <td className="px-4 py-3">
                      <div className="flex items-center justify-end gap-1.5 text-[11px]">
                        <button
                          onClick={() => navigate(`/stock/ai?code=${w.code}`)}
                          className="rounded border border-border/50 px-1.5 py-0.5 text-muted-foreground hover:border-primary/40 hover:text-primary"
                        >
                          诊股
                        </button>
                        <button
                          onClick={() => navigate(`/stock/tech?code=${w.code}`)}
                          className="rounded border border-border/50 px-1.5 py-0.5 text-muted-foreground hover:border-primary/40 hover:text-primary"
                        >
                          技术面
                        </button>
                        <button
                          onClick={() => remove(w.code)}
                          className="rounded p-1 text-muted-foreground/60 hover:text-red-500"
                          aria-label={`删除 ${w.code}`}
                        >
                          <Trash2 className="h-3.5 w-3.5" />
                        </button>
                      </div>
                    </td>
                  </tr>
                )
              })}
            </tbody>
          </table>
        </div>
      )}
    </div>
  )
}
