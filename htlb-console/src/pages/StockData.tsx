import { useCallback, useEffect, useState } from 'react'
import { HardDriveDownload, RefreshCw, Trash2 } from 'lucide-react'
import { api, postApi, requestApi } from '../api'
import { cn } from '../lib/utils'
import { normalizeStockCode } from '../lib/stock'

/**
 * 行情爬库页（/stock/data）
 *
 * 历史日 K 爬取 + 本地落库（datasets/stock/{code}_day.json，增量合并去重）。
 * 数据源状态（Ollama / 爬库目录）由 /v1/status 返回，供确认依赖是否就绪。
 */

type StoreItem = {
  code: string
  count?: number
  from?: string
  to?: string
  saved_at?: string
  size_kb?: number
}

type CrawlResult = {
  code: string
  count?: number
  from?: string
  to?: string
  new_rows?: number
}

type StatusResp = {
  ollama?: boolean
  model_ready?: boolean
  model?: string
  store_dir?: string
  store_count?: number
  browser?: {
    enabled?: boolean
    running?: boolean
    ready?: boolean
    package?: string
    last_error?: string
  }
}

const DAY_OPTIONS = [120, 250, 500, 800]

export default function StockData() {
  const [codeInput, setCodeInput] = useState('')
  const [days, setDays] = useState(250)
  const [items, setItems] = useState<StoreItem[]>([])
  const [storeDir, setStoreDir] = useState('')
  const [status, setStatus] = useState<StatusResp | null>(null)
  const [crawling, setCrawling] = useState(false)
  const [loading, setLoading] = useState(false)
  const [lastResult, setLastResult] = useState<CrawlResult | null>(null)
  const [err, setErr] = useState('')
  const [probing, setProbing] = useState(false)
  const [probeMsg, setProbeMsg] = useState('')

  const refreshStore = useCallback(async () => {
    setLoading(true)
    try {
      const resp = (await api('/api/htlb/stock/store')) as { dir?: string; items?: StoreItem[] } | null
      setItems(resp?.items ?? [])
      setStoreDir(resp?.dir ?? '')
    } catch (e) {
      setErr(e instanceof Error ? e.message : String(e))
    } finally {
      setLoading(false)
    }
  }, [])

  const refreshStatus = useCallback(async () => {
    try {
      setStatus((await api('/api/htlb/stock/status')) as StatusResp | null)
    } catch {
      setStatus(null)
    }
  }, [])

  useEffect(() => {
    refreshStore()
    refreshStatus()
  }, [refreshStore, refreshStatus])

  const crawl = async () => {
    const c = normalizeStockCode(codeInput)
    if (!c) {
      setErr('无法识别的代码：请输入 6 位数字')
      return
    }
    setErr('')
    setCrawling(true)
    setLastResult(null)
    try {
      const resp = (await postApi('/api/htlb/stock/crawl', { code: c, days })) as CrawlResult | null
      if (!resp?.code) throw new Error('爬取失败：服务未返回结果')
      setLastResult(resp)
      await refreshStore()
    } catch (e) {
      setErr(e instanceof Error ? e.message : String(e))
    } finally {
      setCrawling(false)
    }
  }

  const probeBrowser = async () => {
    setProbing(true)
    setProbeMsg('')
    try {
      const r = (await api('/api/htlb/stock/browser/probe')) as {
        browser?: StatusResp['browser']
        sample?: string
      } | null
      setStatus((s) => (s ? { ...s, browser: r?.browser ?? s.browser } : s))
      setProbeMsg(
        r?.browser?.ready
          ? `连通正常：已打开示例页（${r?.sample?.slice(0, 18) ?? ''}…）`
          : '已启动但未就绪',
      )
    } catch (e) {
      setProbeMsg(e instanceof Error ? e.message : String(e))
    } finally {
      setProbing(false)
    }
  }

  const remove = async (code: string) => {
    setErr('')
    try {
      await requestApi('/api/htlb/stock/store', { method: 'DELETE', params: { code } })
      await refreshStore()
    } catch (e) {
      setErr(e instanceof Error ? e.message : String(e))
    }
  }

  return (
    <div className="mx-auto max-w-3xl px-4 py-6">
      <div className="mb-4">
        <h1 className="flex items-center gap-2 text-lg font-semibold">
          <HardDriveDownload className="h-5 w-5 text-primary" /> 行情爬库
        </h1>
        <p className="mt-1 text-xs text-muted-foreground">
          从腾讯免费接口爬取前复权日 K，增量合并落库到 datasets/stock/（同代码重复爬取按日期去重补齐）。
        </p>
      </div>

      {/* 爬取表单 */}
      <div className="mb-4 flex flex-wrap items-center gap-2">
        <input
          value={codeInput}
          onChange={(e) => setCodeInput(e.target.value)}
          onKeyDown={(e) => e.key === 'Enter' && crawl()}
          placeholder="股票代码，如 600519"
          className="h-9 w-52 rounded-md border border-border/60 bg-card px-3 text-sm outline-none placeholder:text-muted-foreground/60 focus:ring-1 focus:ring-primary/40"
        />
        <select
          value={days}
          onChange={(e) => setDays(Number(e.target.value))}
          className="h-9 rounded-md border border-border/60 bg-card px-2 text-sm outline-none focus:ring-1 focus:ring-primary/40"
          aria-label="K 线天数"
        >
          {DAY_OPTIONS.map((d) => (
            <option key={d} value={d}>
              近 {d} 日
            </option>
          ))}
        </select>
        <button
          onClick={crawl}
          disabled={crawling}
          className="flex h-9 items-center gap-1.5 rounded-md bg-primary px-3.5 text-sm font-medium text-primary-foreground transition-opacity hover:opacity-90 disabled:opacity-50"
        >
          <RefreshCw className={cn('h-3.5 w-3.5', crawling && 'animate-spin')} />
          {crawling ? '爬取中…' : '爬取并入库'}
        </button>
      </div>

      {err && (
        <div className="mb-4 rounded-md border border-red-500/30 bg-red-500/5 px-3 py-2 text-xs text-red-600 dark:text-red-400">
          {err}
        </div>
      )}

      {lastResult && (
        <div className="mb-4 rounded-md border border-emerald-500/30 bg-emerald-500/5 px-3 py-2 text-xs text-emerald-700 dark:text-emerald-400">
          {lastResult.code} 入库成功：本次拉取 {lastResult.new_rows ?? '--'} 条，合并后共 {lastResult.count ?? '--'} 条
          （{lastResult.from} ~ {lastResult.to}）。
        </div>
      )}

      {/* 依赖状态 */}
      <div className="mb-4 grid grid-cols-2 gap-3 sm:grid-cols-4">
        <div className="rounded-lg border border-border/50 bg-card px-3 py-2.5">
          <div className="text-[11px] text-muted-foreground">本地服务</div>
          <div className="mt-0.5 text-sm font-medium">{status ? '在线' : '离线'}</div>
        </div>
        <div className="rounded-lg border border-border/50 bg-card px-3 py-2.5">
          <div className="text-[11px] text-muted-foreground">Ollama（诊股依赖）</div>
          <div className="mt-0.5 text-sm font-medium">
            {status?.ollama ? (status.model_ready ? `就绪（${status.model}）` : '在线但模型未拉取') : '离线'}
          </div>
        </div>
        <div className="rounded-lg border border-border/50 bg-card px-3 py-2.5">
          <div className="text-[11px] text-muted-foreground">已入库股票</div>
          <div className="mt-0.5 text-sm font-medium">{status?.store_count ?? items.length} 只</div>
        </div>
        <div className="rounded-lg border border-border/50 bg-card px-3 py-2.5">
          <div className="flex items-center gap-1 text-[11px] text-muted-foreground">
            浏览器 MCP（新闻正文）
            <button
              onClick={probeBrowser}
              disabled={probing}
              className="ml-auto text-[10px] underline decoration-dotted underline-offset-2 hover:text-foreground disabled:opacity-50"
            >
              {probing ? '自检中…' : '自检'}
            </button>
          </div>
          <div className="mt-0.5 text-sm font-medium">
            {status?.browser?.ready ? '已接入' : status?.browser?.enabled ? '待唤醒' : '未启用'}
          </div>
          {(probeMsg || status?.browser?.last_error) && (
            <div
              className="mt-1 line-clamp-2 text-[10px] leading-snug text-muted-foreground/80"
              title={probeMsg || status?.browser?.last_error}
            >
              {probeMsg || status?.browser?.last_error}
            </div>
          )}
        </div>
      </div>

      {/* 爬库清单 */}
      <div className="flex items-center justify-between">
        <div className="mb-2 text-sm font-medium">本地库清单 {storeDir && <span className="ml-1 text-[11px] font-normal text-muted-foreground">{storeDir}</span>}</div>
        <button
          onClick={refreshStore}
          className="mb-2 flex h-7 items-center gap-1 rounded-md border border-border/60 px-2 text-[11px] text-muted-foreground hover:text-foreground"
        >
          <RefreshCw className={cn('h-3 w-3', loading && 'animate-spin')} /> 刷新
        </button>
      </div>
      {items.length === 0 ? (
        <div className="rounded-xl border border-dashed border-border/60 py-12 text-center text-sm text-muted-foreground">
          本地库还是空的。输入代码爬一次日 K 试试。
        </div>
      ) : (
        <div className="overflow-x-auto rounded-xl border border-border/50 bg-card">
          <table className="w-full text-sm">
            <thead>
              <tr className="border-b border-border/50 text-left text-xs text-muted-foreground">
                <th className="px-4 py-2.5 font-medium">代码</th>
                <th className="px-3 py-2.5 text-right font-medium">条数</th>
                <th className="px-3 py-2.5 font-medium">区间</th>
                <th className="px-3 py-2.5 font-medium">入库时间</th>
                <th className="px-3 py-2.5 text-right font-medium">大小</th>
                <th className="px-4 py-2.5" />
              </tr>
            </thead>
            <tbody>
              {items.map((it) => (
                <tr key={it.code} className="border-b border-border/30 last:border-0 hover:bg-black/[0.02] dark:hover:bg-white/[0.03]">
                  <td className="px-4 py-2.5 font-mono text-[13px]">{it.code}</td>
                  <td className="px-3 py-2.5 text-right font-mono tabular-nums">{it.count ?? '--'}</td>
                  <td className="px-3 py-2.5 text-xs text-muted-foreground">
                    {it.from} ~ {it.to}
                  </td>
                  <td className="px-3 py-2.5 text-xs text-muted-foreground">{it.saved_at}</td>
                  <td className="px-3 py-2.5 text-right text-xs text-muted-foreground">{it.size_kb} KB</td>
                  <td className="px-4 py-2.5 text-right">
                    <button
                      onClick={() => remove(it.code)}
                      className="rounded p-1 text-muted-foreground/60 hover:text-red-500"
                      aria-label={`删除 ${it.code}`}
                    >
                      <Trash2 className="h-3.5 w-3.5" />
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  )
}
