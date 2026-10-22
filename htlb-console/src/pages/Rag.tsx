import { useEffect, useState } from 'react'
import { Database, Search, Loader2, AlertTriangle, ChevronDown, ChevronRight } from 'lucide-react'
import { api, statusApi } from '../api'
import { cn } from '../lib/utils'

/**
 * RAG 检索页（/rag）
 *
 * 数据来源：后端 GET /api/htlb/rag/search（htlb-knowledge 薄代理 → 本地 Python rag_server）。
 * 检索在本地完成：SQLite FTS5 + 中文 bigram + BM25；mode=vector/hybrid 时叠加
 * BGE-small-zh-v1.5 向量通道，两者以 RRF 融合。
 *
 * 与「确定性测算」页的分工：这里出来的每一条都**带出处**（cite / source / license），
 * 可溯源、可核对；八字/奇门那种排盘则是算出来的，不走检索。两条通道互不替代。
 *
 * 页面上会明说当前结果是否真的过了语义通道——向量索引缺失时服务会自动降级成
 * 纯关键词，不报错但召回变差，这个差别必须让用户看得见。
 */

/** 知识模块：A–L 共 12 个，与检索库 module 字段一致 */
const MODULES = [
  { value: '', label: '全部模块' },
  { value: 'A', label: 'A 人生指南' },
  { value: 'B', label: 'B 人格' },
  { value: 'C', label: 'C 八字' },
  { value: 'D', label: 'D 五行卦象' },
  { value: 'E', label: 'E 奇门' },
  { value: 'F', label: 'F 星座' },
  { value: 'G', label: 'G 日历' },
  { value: 'H', label: 'H 易经' },
  { value: 'I', label: 'I 道德经' },
  { value: 'J', label: 'J 孙子兵法' },
  { value: 'K', label: 'K 战国策' },
  { value: 'L', label: 'L 齐民要术' },
]

const MODES = [
  { value: 'hybrid', label: '混合（推荐）' },
  { value: 'keyword', label: '关键词' },
  { value: 'vector', label: '向量' },
]

const PRESETS = [
  '换工作要注意什么',
  '长期熬夜值不值',
  '租房押金的坑',
  '怎么跟父母谈钱',
  '体检该查哪些项目',
]

type Meta = {
  entry_no?: number
  section_no?: number
  section_title?: string
  cite?: string
  grade?: string
  scope?: string
  ratio?: string
  cost_money?: string
  cost_time?: string
  cost_will?: string
}

type Hit = {
  rank?: number
  chunk_id?: string
  module?: string
  kind?: string
  title?: string
  body?: string
  meta?: Meta
  nchars?: number
  source?: string
  license?: string
  score?: number
  rrf?: number
}

type SearchResp = {
  ok?: boolean
  query?: string
  mode?: string
  expanded?: string
  count?: number
  hits?: Hit[]
  vector?: { ready?: boolean; model?: boolean; chunks?: number; vectors?: number }
  context?: string
}

type Health = {
  ok?: boolean
  service?: string
  db?: string
  vector?: { ready?: boolean; model?: boolean; chunks?: number; vectors?: number }
}

const EXAMPLE_KEYS = ['换工作', '熬夜', '押金', '父母', '体检']

function gradeClass(g?: string) {
  const k = (g || '').toUpperCase()
  if (k === 'A') return 'ht-grade ht-grade-a'
  if (k === 'B') return 'ht-grade ht-grade-b'
  return 'ht-grade ht-grade-c'
}

export default function Rag() {
  const [q, setQ] = useState('')
  const [module, setModule] = useState('')
  const [mode, setMode] = useState('hybrid')
  const [topK, setTopK] = useState(8)
  const [withContext, setWithContext] = useState(false)

  const [resp, setResp] = useState<SearchResp | null>(null)
  const [loading, setLoading] = useState(false)
  const [err, setErr] = useState('')
  const [online, setOnline] = useState<boolean | null>(null)
  const [health, setHealth] = useState<Health | null>(null)
  const [openId, setOpenId] = useState<string | null>(null)

  const search = async (override?: string) => {
    const query = (override ?? q).trim()
    if (!query) {
      setErr('请输入检索内容')
      return
    }
    setLoading(true)
    setErr('')
    try {
      const data = (await api('/api/htlb/rag/search', {
        q: query,
        module: module || undefined,
        topK,
        mode,
        context: withContext || undefined,
      })) as SearchResp | null
      setResp(data)
    } catch (e) {
      setResp(null)
      setErr((e as Error).message || '检索失败')
    } finally {
      setLoading(false)
    }
  }

  // 挂载先探服务在线与向量通道状态
  useEffect(() => {
    statusApi('/api/htlb/rag/status')
      .then((s) => setOnline(s === 'online'))
      .catch(() => setOnline(false))
    api('/api/htlb/rag/health')
      .then((h) => setHealth(h as Health))
      .catch(() => setHealth(null))
  }, [])

  const hits = resp?.hits ?? []
  const vectorReady = resp?.vector?.ready ?? health?.vector?.ready
  const degraded = mode !== 'keyword' && vectorReady === false

  return (
    <div className="max-w-4xl mx-auto px-5 md:px-8 py-8">
      <section className="mb-6 flex items-start justify-between gap-4">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight">RAG 检索</h1>
          <p className="ht-muted mt-1.5">
            SQLite FTS5 + 中文 bigram + BM25 · 向量通道 RRF 融合 · 每条结果都带出处，可溯源
          </p>
        </div>
        <div className="flex shrink-0 flex-col items-end gap-1">
          {online !== null && (
            <span
              className={cn(
                'text-[11px] px-2 py-1 rounded-full border',
                online
                  ? 'border-primary/25 text-primary bg-primary/10'
                  : 'border-border text-muted-foreground bg-black/5 dark:bg-white/5',
              )}
            >
              {online ? '服务在线' : '服务离线'}
            </span>
          )}
          {health?.vector && (
            <span
              className={cn(
                'text-[11px] px-2 py-1 rounded-full border',
                health.vector.ready
                  ? 'border-primary/25 text-primary bg-primary/10'
                  : 'border-amber-500/30 text-amber-700 dark:text-amber-500 bg-amber-500/10',
              )}
            >
              {health.vector.ready
                ? `向量 ${health.vector.vectors ?? 0} 条`
                : '向量未就绪'}
            </span>
          )}
        </div>
      </section>

      <div className="ht-card p-4 mb-5">
        <div className="flex items-center gap-2">
          <input
            className="ht-input"
            placeholder="检索条目、断语、人生策略…"
            value={q}
            onChange={(e) => setQ(e.target.value)}
            onKeyDown={(e) => {
              if (e.key === 'Enter') search()
            }}
          />
          <button
            className="ht-btn ht-btn-primary shrink-0"
            disabled={loading}
            onClick={() => search()}
          >
            {loading ? <Loader2 className="w-4 h-4 animate-spin" /> : <Search className="w-4 h-4" />}
            {loading ? '检索中…' : '检索'}
          </button>
        </div>

        <div className="mt-3 flex flex-wrap items-center gap-3">
          <label className="flex items-center gap-1.5 text-[12px] text-muted-foreground">
            模块
            <select
              className="ht-input !w-auto !py-1 text-[12px]"
              value={module}
              onChange={(e) => setModule(e.target.value)}
            >
              {MODULES.map((m) => (
                <option key={m.value} value={m.value}>
                  {m.label}
                </option>
              ))}
            </select>
          </label>

          <label className="flex items-center gap-1.5 text-[12px] text-muted-foreground">
            通道
            <select
              className="ht-input !w-auto !py-1 text-[12px]"
              value={mode}
              onChange={(e) => setMode(e.target.value)}
            >
              {MODES.map((m) => (
                <option key={m.value} value={m.value}>
                  {m.label}
                </option>
              ))}
            </select>
          </label>

          <label className="flex items-center gap-1.5 text-[12px] text-muted-foreground">
            条数
            <select
              className="ht-input !w-auto !py-1 text-[12px]"
              value={topK}
              onChange={(e) => setTopK(Number(e.target.value))}
            >
              {[5, 8, 15, 25].map((n) => (
                <option key={n} value={n}>
                  {n}
                </option>
              ))}
            </select>
          </label>

          <label className="flex items-center gap-1.5 text-[12px] text-muted-foreground">
            <input
              type="checkbox"
              className="accent-primary"
              checked={withContext}
              onChange={(e) => setWithContext(e.target.checked)}
            />
            返回拼装上下文
          </label>
        </div>

        <div className="mt-3 flex flex-wrap gap-1.5">
          {PRESETS.map((s) => (
            <button
              key={s}
              className="ht-tag !h-6 !text-[11px] hover:bg-black/10 dark:hover:bg-white/20 transition-colors"
              onClick={() => {
                setQ(s)
                search(s)
              }}
            >
              {s}
            </button>
          ))}
        </div>

        {online === false && (
          <p className="mt-3 text-[12px] text-amber-700 dark:text-amber-500">
            本地检索服务未运行，无法检索。需先启动：<code>python tools/rag_server.py</code>
          </p>
        )}
        {err && <p className="mt-3 text-[13px] text-destructive">{err}</p>}
      </div>

      {degraded && (
        <p className="mb-4 flex items-start gap-1.5 text-[12px] text-amber-700 dark:text-amber-500">
          <AlertTriangle className="w-3.5 h-3.5 mt-0.5 shrink-0" />
          <span>
            向量索引未就绪，当前结果已<b>自动降级为纯关键词</b>召回——不报错，但语义相近而措辞不同的
            条目可能捞不到。想恢复语义通道需重建向量索引。
          </span>
        </p>
      )}

      {resp && (
        <div className="mb-3 flex items-center gap-2 text-[12px] text-muted-foreground">
          <Database className="w-3.5 h-3.5" />
          <span>
            命中 {resp.count ?? hits.length} 条 · 通道 {resp.mode}
          </span>
          {resp.expanded && resp.expanded !== resp.query && (
            <span className="ht-tag">改写：{resp.expanded}</span>
          )}
        </div>
      )}

      <div className="flex flex-col gap-3">
        {hits.map((h) => {
          const id = h.chunk_id || String(h.rank)
          const open = openId === id
          const body = h.body ?? ''
          const brief = body.length > 240 ? body.slice(0, 240) + '…' : body
          return (
            <article key={id} className="ht-card p-4">
              <div className="flex items-start justify-between gap-3">
                <div className="min-w-0">
                  <div className="flex flex-wrap items-center gap-1.5 mb-1.5">
                    <span className="ht-tag">#{h.rank}</span>
                    {h.module && <span className="ht-tag">模块 {h.module}</span>}
                    {h.meta?.grade && <span className={gradeClass(h.meta.grade)}>{h.meta.grade}</span>}
                    {h.meta?.cite && (
                      <span className="text-[11px] text-muted-foreground">{h.meta.cite}</span>
                    )}
                    {h.score !== undefined && (
                      <span className="text-[11px] text-muted-foreground">
                        BM25 {h.score.toFixed(1)}
                      </span>
                    )}
                    {h.rrf !== undefined && (
                      <span className="text-[11px] text-muted-foreground">
                        RRF {h.rrf.toFixed(4)}
                      </span>
                    )}
                  </div>
                  <h2 className="text-[14px] font-medium leading-snug">{h.title}</h2>
                </div>
              </div>

              <p className="mt-2 text-[13px] leading-relaxed text-foreground/85 whitespace-pre-wrap">
                {open ? body : brief}
              </p>

              {body.length > 240 && (
                <button
                  className="mt-1.5 flex items-center gap-1 text-[12px] text-primary hover:underline"
                  onClick={() => setOpenId(open ? null : id)}
                >
                  {open ? <ChevronDown className="w-3.5 h-3.5" /> : <ChevronRight className="w-3.5 h-3.5" />}
                  {open ? '收起' : `展开全文（${body.length} 字）`}
                </button>
              )}

              {h.meta && (
                <div className="mt-2.5 flex flex-wrap gap-1.5">
                  {h.meta.section_title && <span className="ht-tag">{h.meta.section_title}</span>}
                  {h.meta.scope && <span className="ht-tag">影响 {h.meta.scope}</span>}
                  {h.meta.ratio && <span className="ht-tag">幅度 {h.meta.ratio}</span>}
                  {h.meta.cost_money && h.meta.cost_money !== '0' && (
                    <span className="ht-tag ht-tag-cost">花费 {h.meta.cost_money}</span>
                  )}
                  {h.meta.cost_time && <span className="ht-tag">耗时 {h.meta.cost_time}</span>}
                  {h.meta.cost_will === '是' && <span className="ht-tag">需意志力</span>}
                </div>
              )}

              <div className="mt-2.5 pt-2 border-t border-border/50 flex items-center justify-between text-[11px] text-muted-foreground">
                <span>
                  出处 {h.source || '—'}
                  {h.license ? ` · ${h.license}` : ''}
                </span>
                <span className="font-mono">{h.chunk_id}</span>
              </div>
            </article>
          )
        })}

        {resp && !hits.length && !loading && (
          <div className="ht-card p-8 text-center">
            <p className="ht-muted">没有命中条目。换个说法，或放宽模块/条数限制再试。</p>
          </div>
        )}

        {!resp && !loading && (
          <div className="ht-card p-8 text-center">
            <Database className="w-7 h-7 mx-auto mb-2 text-muted-foreground/40" strokeWidth={1.5} />
            <p className="ht-muted">
              输入问题开始检索，例如：
              {EXAMPLE_KEYS.map((k, i) => (
                <span key={k}>
                  {i > 0 && '、'}
                  <button className="ht-link" onClick={() => { setQ(k); search(k) }}>
                    {k}
                  </button>
                </span>
              ))}
            </p>
          </div>
        )}
      </div>

      {resp?.context && (
        <section className="ht-card p-4 mt-5">
          <h2 className="text-sm font-medium mb-2">拼装上下文</h2>
          <pre className="whitespace-pre-wrap text-[12px] leading-relaxed text-foreground/80 font-sans">
            {resp.context}
          </pre>
        </section>
      )}
    </div>
  )
}
