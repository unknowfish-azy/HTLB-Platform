import { useCallback, useEffect, useState } from 'react'
import { useSearchParams } from 'react-router-dom'
import { Bot, RefreshCw } from 'lucide-react'
import { postApi } from '../api'
import { cn } from '../lib/utils'
import { loadWatch, normalizeStockCode, type WatchItem } from '../lib/stock'

/**
 * AI 智能诊股页（/stock/ai）
 *
 * 唯一会调大模型的股票入口（对齐项目「智能体」分层）：本地 Python 服务
 * 把实时行情、确定性指标、新闻标题组装后交给本地 Ollama，按
 * 技术面分析师 → 资金情绪分析师 → 多头 → 空头 → 风控 的多角色结构推演
 * （借鉴开源 TradingAgents 的多智能体分工），报告为 Markdown 轻量渲染。
 */

type MarketItem = { name?: string; price?: number; change_pct?: number }
type FundFlow = {
  days?: number
  main_today_wan?: number
  main_sum_wan?: number
  super_large_today_wan?: number
  large_today_wan?: number
  source?: string
}
type Profile = { industry?: string; region?: string; concepts?: string[] }

type AnalyzeResp = {
  code: string
  name?: string
  report: string
  score?: number
  trend?: string
  snapshot?: {
    news_count?: number
    news_scope?: string | null
    news_source?: string | null
    news_browser_used?: number
    market?: MarketItem[]
    fund_flow?: FundFlow | null
    profile?: Profile | null
    browser?: { enabled?: boolean; ready?: boolean; last_error?: string }
  }
}

const fmtPct = (v?: number) => (typeof v === 'number' ? `${v > 0 ? '+' : ''}${v.toFixed(2)}%` : '—')
const fmtWan = (v?: number) =>
  typeof v === 'number' ? `${v > 0 ? '+' : ''}${Math.round(v).toLocaleString('zh-CN')}万` : '—'

/** 诊股报告轻量渲染：支持 【小节】、# 标题、- 列表、**加粗**，不用毛笔字体 */
function ReportLite({ text }: { text: string }) {
  const inline = (line: string, key: string) => {
    const parts = line.split(/(\*\*[^*]+\*\*)/g)
    return parts.map((p, i) =>
      p.startsWith('**') && p.endsWith('**') ? (
        <strong key={`${key}-${i}`} className="font-semibold">{p.slice(2, -2)}</strong>
      ) : (
        <span key={`${key}-${i}`}>{p}</span>
      ),
    )
  }
  const blocks: Array<{ type: 'h' | 'p' | 'ul'; lines: string[] }> = []
  for (const raw of text.replace(/\r/g, '').split('\n')) {
    const line = raw.trim()
    if (!line) continue
    if (/^[-—*_·]{3,}$/.test(line)) continue
    const last = blocks[blocks.length - 1]
    const bracket = line.match(/^【(.+?)】[：:]?\s*(.*)$/)
    const hash = line.match(/^#{1,4}\s+(.*)$/)
    const li = line.match(/^[-*]\s+(.*)$/)
    if (bracket || hash) {
      blocks.push({ type: 'h', lines: bracket ? [bracket[1], bracket[2]] : [hash![1]] })
    } else if (li) {
      if (last?.type === 'ul') last.lines.push(li[1])
      else blocks.push({ type: 'ul', lines: [li[1]] })
    } else {
      blocks.push({ type: 'p', lines: [line] })
    }
  }
  return (
    <div className="flex flex-col gap-1.5 text-[14px] leading-[1.85] text-foreground/90">
      {blocks.map((b, i) =>
        b.type === 'h' ? (
          <div key={i} className="mt-3 flex items-center gap-2 first:mt-0">
            <span className="h-3.5 w-0.5 shrink-0 rounded bg-primary/70" />
            <span className="text-[15px] font-semibold">{b.lines[0]}</span>
            {b.lines[1] && <span className="text-xs text-muted-foreground">{b.lines[1]}</span>}
          </div>
        ) : b.type === 'ul' ? (
          <ul key={i} className="flex flex-col gap-1 pl-1">
            {b.lines.map((l, j) => (
              <li key={j} className="flex gap-2">
                <span className="mt-[9px] h-1 w-1 shrink-0 rounded-full bg-primary/50" />
                <span>{inline(l, `${i}-${j}`)}</span>
              </li>
            ))}
          </ul>
        ) : (
          <p key={i}>{inline(b.lines[0], `p${i}`)}</p>
        ),
      )}
    </div>
  )
}

export default function StockAI() {
  const [params, setParams] = useSearchParams()
  const [watch] = useState<WatchItem[]>(() => loadWatch())
  const [codeInput, setCodeInput] = useState(params.get('code') ?? '')
  const [loading, setLoading] = useState(false)
  const [err, setErr] = useState('')
  const [result, setResult] = useState<AnalyzeResp | null>(null)

  const run = useCallback(async (raw: string) => {
    const c = normalizeStockCode(raw)
    if (!c) {
      setErr('无法识别的代码：请输入 6 位数字')
      return
    }
    setErr('')
    setResult(null)
    setLoading(true)
    try {
      const resp = (await postApi('/api/htlb/stock/analyze', { code: c, days: 120 })) as AnalyzeResp | null
      if (!resp?.report) throw new Error('服务未返回研判报告')
      setResult(resp)
    } catch (e) {
      setErr(e instanceof Error ? e.message : String(e))
    } finally {
      setLoading(false)
    }
  }, [])

  useEffect(() => {
    const c = params.get('code')
    if (c) {
      setCodeInput(c)
      run(c)
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [params])

  const pick = (c: string) => {
    setCodeInput(c)
    setParams({ code: c })
    run(c)
  }

  return (
    <div className="mx-auto max-w-3xl px-4 py-6">
      <div className="mb-4">
        <h1 className="flex items-center gap-2 text-lg font-semibold">
          <Bot className="h-5 w-5 text-primary" /> AI 智能诊股
        </h1>
        <p className="mt-1 text-xs text-muted-foreground">
          本地 Ollama 多角色推演（技术面 → 资金情绪 → 多头 → 空头 → 风控，借鉴开源 TradingAgents 分工）；
          输出仅作研究与参考，不构成投资建议。生成约需 30–90 秒。
        </p>
      </div>

      {/* 输入 + 自选股快捷 */}
      <div className="mb-4 flex flex-wrap items-center gap-2">
        <input
          value={codeInput}
          onChange={(e) => setCodeInput(e.target.value)}
          onKeyDown={(e) => e.key === 'Enter' && run(codeInput)}
          placeholder="股票代码，如 600519"
          className="h-9 w-52 rounded-md border border-border/60 bg-card px-3 text-sm outline-none placeholder:text-muted-foreground/60 focus:ring-1 focus:ring-primary/40"
        />
        <button
          onClick={() => run(codeInput)}
          disabled={loading}
          className="flex h-9 items-center gap-1.5 rounded-md bg-primary px-3.5 text-sm font-medium text-primary-foreground transition-opacity hover:opacity-90 disabled:opacity-50"
        >
          {loading ? <RefreshCw className="h-3.5 w-3.5 animate-spin" /> : <Bot className="h-4 w-4" />}
          {loading ? '推演中…' : '开始诊股'}
        </button>
        {watch.length > 0 && (
          <div className="flex flex-wrap items-center gap-1.5">
            {watch.slice(0, 6).map((w) => (
              <button
                key={w.code}
                onClick={() => pick(w.code)}
                className="h-7 rounded-full border border-border/50 px-2.5 text-[11px] text-muted-foreground transition-colors hover:border-primary/40 hover:text-foreground"
              >
                {w.name || w.code}
              </button>
            ))}
          </div>
        )}
      </div>

      {err && (
        <div className="mb-4 rounded-md border border-red-500/30 bg-red-500/5 px-3 py-2 text-xs text-red-600 dark:text-red-400">
          {err}
        </div>
      )}

      {loading && (
        <div className="flex flex-col items-center gap-3 rounded-xl border border-dashed border-border/60 py-16 text-sm text-muted-foreground">
          <RefreshCw className="h-6 w-6 animate-spin text-primary/60" />
          正在爬取行情与新闻，并让本地模型多角色推演…
        </div>
      )}

      {result && !loading && (
        <div className="flex flex-col gap-4">
          {/* 结论头 */}
          <div className="flex flex-wrap items-center gap-3 rounded-xl border border-border/50 bg-card px-4 py-3">
            <div>
              <div className="text-sm font-semibold">{result.name || result.code}</div>
              <div className="text-[11px] text-muted-foreground">{result.code}</div>
            </div>
            {result.score !== undefined && result.score !== null && (
              <div className="flex items-center gap-1.5">
                <span className="text-[11px] text-muted-foreground">综合评分</span>
                <span
                  className={cn(
                    'rounded-md px-2 py-0.5 font-mono text-sm font-bold tabular-nums',
                    result.score >= 70
                      ? 'bg-red-500/10 text-red-600 dark:text-red-400'
                      : result.score <= 40
                        ? 'bg-emerald-500/10 text-emerald-600 dark:text-emerald-400'
                        : 'bg-amber-500/10 text-amber-600 dark:text-amber-500',
                  )}
                >
                  {result.score}/100
                </span>
              </div>
            )}
            {result.trend && (
              <div className="flex items-center gap-1.5">
                <span className="text-[11px] text-muted-foreground">趋势</span>
                <span className="rounded-md bg-primary/10 px-2 py-0.5 text-sm font-semibold text-primary">
                  {result.trend}
                </span>
              </div>
            )}
            <div className="ml-auto text-[11px] text-muted-foreground">
              {result.snapshot?.news_count
                ? `参考新闻 ${result.snapshot.news_count} 条${result.snapshot.news_scope === 'market' ? '（大盘要闻）' : ''}${result.snapshot.news_browser_used ? ` · 正文 ${result.snapshot.news_browser_used} 条` : ''}`
                : '新闻源暂缺，仅基于行情与指标'}
            </div>

            {/* 数据来源明细：板块 / 大盘 / 资金流 / 浏览器 MCP */}
            <div className="w-full border-t border-border/40 pt-2 text-[11px] text-muted-foreground">
              <div className="flex flex-wrap items-center gap-x-4 gap-y-1">
                {result.snapshot?.profile?.industry && (
                  <span>板块：{result.snapshot.profile.industry}</span>
                )}
                {!!result.snapshot?.market?.length && (
                  <span>
                    大盘：
                    {result.snapshot.market
                      .slice(0, 2)
                      .map((m) => `${m.name} ${fmtPct(m.change_pct)}`)
                      .join(' · ')}
                  </span>
                )}
                {result.snapshot?.fund_flow && (
                  <span>
                    主力资金：今日 {fmtWan(result.snapshot.fund_flow.main_today_wan)} · 近
                    {result.snapshot.fund_flow.days ?? 5}日累计{' '}
                    {fmtWan(result.snapshot.fund_flow.main_sum_wan)}
                  </span>
                )}
                {result.snapshot?.browser && (
                  <span
                    className={cn(
                      result.snapshot.browser.ready && 'text-emerald-600 dark:text-emerald-400',
                    )}
                    title={result.snapshot.browser.last_error || 'Playwright MCP 驱动无头浏览器抓取新闻正文'}
                  >
                    浏览器 MCP：
                    {result.snapshot.browser.ready
                      ? '已接入'
                      : result.snapshot.browser.enabled
                        ? '待唤醒'
                        : '未启用'}
                  </span>
                )}
              </div>
            </div>
          </div>

          {/* 报告 */}
          <div className="rounded-xl border border-border/50 bg-card px-5 py-4">
            <ReportLite text={result.report} />
          </div>

          <p className="text-center text-[11px] text-muted-foreground/70">
            本报告由本地小模型基于有限数据生成，可能存在错漏；所有内容仅作研究与参考，不构成投资建议。
          </p>
        </div>
      )}
    </div>
  )
}
