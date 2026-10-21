import { useCallback, useEffect, useState } from 'react'
import { useSearchParams } from 'react-router-dom'
import { Newspaper, RefreshCw } from 'lucide-react'
import { api } from '../api'
import { cn } from '../lib/utils'
import { normalizeStockCode, type NewsItem } from '../lib/stock'

/**
 * 舆情速览页（/stock/news）
 *
 * 个股相关新闻来自后端 /api/htlb/stock/news（薄代理 → 本地 Python stock_server
 * → 东方财富搜索接口，失败自动降级新浪财经滚动要闻）。
 * 情绪标注是**确定性关键词打分**（利好/利空词表），不调大模型，可复算。
 */

function SentimentBadge({ v }: { v: number }) {
  if (v >= 1)
    return <span className="shrink-0 rounded bg-red-500/10 px-1.5 py-0.5 text-[10px] font-medium text-red-600 dark:text-red-400">偏多</span>
  if (v <= -1)
    return <span className="shrink-0 rounded bg-emerald-500/10 px-1.5 py-0.5 text-[10px] font-medium text-emerald-600 dark:text-emerald-400">偏空</span>
  return <span className="shrink-0 rounded bg-black/5 px-1.5 py-0.5 text-[10px] text-muted-foreground dark:bg-white/10">中性</span>
}

export default function StockNews() {
  const [params, setParams] = useSearchParams()
  const [codeInput, setCodeInput] = useState(params.get('code') ?? '')
  const [items, setItems] = useState<NewsItem[]>([])
  const [scope, setScope] = useState<'stock' | 'market' | null>(null)
  const [loading, setLoading] = useState(false)
  const [err, setErr] = useState('')

  const load = useCallback(async (raw: string) => {
    const c = normalizeStockCode(raw)
    if (!c) {
      setErr('无法识别的代码：请输入 6 位数字')
      return
    }
    setErr('')
    setLoading(true)
    try {
      const resp = (await api('/api/htlb/stock/news', { code: c, size: 15 })) as {
        items?: NewsItem[]
        scope?: 'stock' | 'market'
      } | null
      setItems(resp?.items ?? [])
      setScope(resp?.scope ?? null)
      if ((resp?.items ?? []).length === 0) setErr('未取到相关新闻，可稍后重试')
    } catch (e) {
      setItems([])
      setErr(e instanceof Error ? e.message : String(e))
    } finally {
      setLoading(false)
    }
  }, [])

  useEffect(() => {
    const c = params.get('code')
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
    load(codeInput)
  }

  return (
    <div className="mx-auto max-w-3xl px-4 py-6">
      <div className="mb-4">
        <h1 className="flex items-center gap-2 text-lg font-semibold">
          <Newspaper className="h-5 w-5 text-primary" /> 舆情速览
        </h1>
        <p className="mt-1 text-xs text-muted-foreground">
          新闻来自东方财富（失败自动降级新浪财经要闻）；情绪标注为确定性关键词打分，可复算，不构成投资建议。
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
          <RefreshCw className={cn('h-3.5 w-3.5', loading && 'animate-spin')} /> 抓取
        </button>
      </div>

      {err && (
        <div className="mb-4 rounded-md border border-amber-500/30 bg-amber-500/5 px-3 py-2 text-xs text-amber-600 dark:text-amber-500">
          {err}
        </div>
      )}

      {items.length > 0 && (
        <div className="overflow-hidden rounded-xl border border-border/50 bg-card">
          {scope === 'market' && (
            <div className="border-b border-border/40 bg-amber-500/5 px-4 py-2 text-[11px] text-amber-600 dark:text-amber-500">
              个股新闻源暂不可用，以下为新浪财经大盘要闻（仅供参考市场情绪）。
            </div>
          )}
          <ul className="divide-y divide-border/30">
            {items.map((n, i) => (
              <li key={i} className="flex items-start gap-3 px-4 py-3 hover:bg-black/[0.02] dark:hover:bg-white/[0.03]">
                <SentimentBadge v={n.sentiment} />
                <div className="min-w-0 flex-1">
                  {n.url ? (
                    <a
                      href={n.url}
                      target="_blank"
                      rel="noreferrer"
                      className="line-clamp-2 text-sm leading-snug hover:text-primary hover:underline"
                    >
                      {n.title}
                    </a>
                  ) : (
                    <div className="line-clamp-2 text-sm leading-snug">{n.title}</div>
                  )}
                  <div className="mt-1 text-[11px] text-muted-foreground">
                    {n.source} · {n.date || '时间未知'}
                  </div>
                </div>
              </li>
            ))}
          </ul>
        </div>
      )}
    </div>
  )
}
