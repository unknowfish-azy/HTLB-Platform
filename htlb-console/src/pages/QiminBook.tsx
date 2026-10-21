import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { BookOpen, Search as SearchIcon, RotateCcw } from 'lucide-react'
import { cn } from '../lib/utils'
import { api, pageApi } from '../api'
import QiminAnim from '../components/QiminAnim'

/**
 * 人生指南 · 知识库页（/book）
 *
 * 原名「齐民要术」：那是北魏农书，本页与之无关，是雅号被当成了功能名。
 * 菜单与标题统一改回「人生指南」，与数据来源对齐。
 * 数据源：《高性价比人生指南》book/*.md 快照（后端 /api/htlb/* 只读接口）。
 * - 目录模式：34 节逐节浏览，条目卡片带证据分级与四口径；
 * - 检索模式：全文检索 + grade/scope 过滤，结果可指回原文条目详情。
 */

type Stats = {
  entries: number
  sections: number
  dispute: number
  syncedAt: string
  grades: Record<string, number>
}

type Section = {
  sectionNo: number
  title: string
  intro?: string
  entryCount: number
}

type Entry = {
  entryKey: string
  entryNo: number
  sectionNo: number
  sectionTitle?: string
  title: string
  plain?: string
  grade?: string
  scope?: string
  costMoney?: string
  costTime?: string
  costWill?: string
  ratio?: string
  isDispute?: number | boolean
}

const GRADE_STYLE: Record<string, string> = {
  A: 'bg-emerald-500/10 text-emerald-600 dark:text-emerald-400 border-emerald-500/30',
  B: 'bg-amber-500/10 text-amber-600 dark:text-amber-400 border-amber-500/30',
  C: 'bg-slate-500/10 text-slate-600 dark:text-slate-400 border-slate-500/30',
}

export default function QiminBook() {
  const [stats, setStats] = useState<Stats | null>(null)
  const [sections, setSections] = useState<Section[]>([])
  const [activeNo, setActiveNo] = useState<number | null>(null)
  const [entries, setEntries] = useState<Entry[]>([])
  const [loading, setLoading] = useState(false)

  const [q, setQ] = useState('')
  const [fGrade, setFGrade] = useState('')
  const [fScope, setFScope] = useState('')
  const [searchMode, setSearchMode] = useState(false)
  const [searchKey, setSearchKey] = useState('')

  useEffect(() => {
    api('/api/htlb/stats').then(setStats).catch(() => {})
    api('/api/htlb/sections')
      .then((r: Section[]) => {
        setSections(r || [])
        if (r?.length) loadSection(r[0].sectionNo)
      })
      .catch(() => {})
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [])

  const loadSection = async (no: number) => {
    setActiveNo(no)
    setLoading(true)
    try {
      const { rows } = await pageApi('/api/htlb/entries', { sectionNo: no, pageSize: 100 })
      setEntries(rows)
    } catch {
      setEntries([])
    } finally {
      setLoading(false)
    }
  }

  const runSearch = async () => {
    if (!q.trim() && !fGrade && !fScope) return
    setSearchMode(true)
    setSearchKey(q.trim())
    setLoading(true)
    try {
      const { rows } = await pageApi('/api/htlb/search', {
        q: q.trim(),
        grade: fGrade,
        scope: fScope,
        pageNum: 1,
        pageSize: 50,
      })
      setEntries(rows)
    } catch {
      setEntries([])
    } finally {
      setLoading(false)
    }
  }

  const backToBrowse = () => {
    setSearchMode(false)
    setQ('')
    setFGrade('')
    setFScope('')
    if (activeNo != null) loadSection(activeNo)
    else if (sections.length) loadSection(sections[0].sectionNo)
  }

  const activeSection = sections.find((s) => s.sectionNo === activeNo)

  return (
    <div className="mx-auto max-w-5xl px-5 py-8 md:px-8">
      <section className="mb-6">
        <h1 className="text-2xl font-semibold tracking-tight">人生指南 · 知识库</h1>
        <p className="ht-muted mt-1.5">
          《高性价比人生指南》全书快照 · 每条写明成本与收益、证据分级与出处 · 回答只引书内条目，不混排书外数字
        </p>
      </section>

      {/* 3D 竹简·金印·五谷轨道演示（自动循环） */}
      <QiminAnim />

      {/* 全库统计 */}
      {stats && (
        <div className="mb-5 grid grid-cols-2 gap-2 sm:grid-cols-4">
          <div className="ht-card p-3">
            <div className="text-[11px] text-muted-foreground">条目</div>
            <div className="text-xl font-semibold">{stats.entries}</div>
          </div>
          <div className="ht-card p-3">
            <div className="text-[11px] text-muted-foreground">节</div>
            <div className="text-xl font-semibold">{stats.sections}</div>
          </div>
          <div className="ht-card p-3">
            <div className="text-[11px] text-muted-foreground">证据分级</div>
            <div className="text-xl font-semibold">
              <span className="text-emerald-500">A{stats.grades?.A ?? 0}</span>
              <span className="mx-1 text-muted-foreground/50">·</span>
              <span className="text-amber-500">B{stats.grades?.B ?? 0}</span>
              <span className="mx-1 text-muted-foreground/50">·</span>
              <span className="text-muted-foreground">C{stats.grades?.C ?? 0}</span>
            </div>
          </div>
          <div className="ht-card p-3">
            <div className="text-[11px] text-muted-foreground">争议条目</div>
            <div className="text-xl font-semibold">{stats.dispute}</div>
          </div>
        </div>
      )}

      {/* 检索面板 */}
      <div className="ht-card mb-5 p-4">
        <div className="flex flex-wrap items-end gap-2">
          <label className="flex min-w-[200px] flex-1 flex-col gap-1">
            <span className="text-[11px] text-muted-foreground">全文检索</span>
            <div className="flex items-center gap-1.5">
              <SearchIcon className="h-4 w-4 shrink-0 text-muted-foreground/60" />
              <input
                className="ht-input"
                placeholder="如：安全带 / 疫苗 / 房租 / 担保"
                value={q}
                onChange={(e) => setQ(e.target.value)}
                onKeyDown={(e) => e.key === 'Enter' && runSearch()}
              />
            </div>
          </label>
          <label className="flex flex-col gap-1">
            <span className="text-[11px] text-muted-foreground">证据分级</span>
            <select className="ht-input !w-auto" value={fGrade} onChange={(e) => setFGrade(e.target.value)}>
              <option value="">全部</option>
              <option value="A">A · 证据最硬</option>
              <option value="B">B</option>
              <option value="C">C</option>
            </select>
          </label>
          <label className="flex flex-col gap-1">
            <span className="text-[11px] text-muted-foreground">口径</span>
            <select className="ht-input !w-auto" value={fScope} onChange={(e) => setFScope(e.target.value)}>
              <option value="">全部</option>
              <option value="死亡率">死亡率</option>
              <option value="时间">时间</option>
              <option value="金钱">金钱</option>
              <option value="自由">自由</option>
            </select>
          </label>
          <button className="ht-btn" onClick={runSearch} disabled={loading}>
            检索
          </button>
          {searchMode && (
            <button className="ht-btn ht-btn-ghost" onClick={backToBrowse}>
              <RotateCcw className="mr-1 h-3.5 w-3.5" /> 返回目录
            </button>
          )}
        </div>
      </div>

      {/* 目录 + 条目 */}
      <div className="grid gap-4 md:grid-cols-[250px_1fr]">
        {/* 左：34 节目录 */}
        <aside className="ht-card max-h-[640px] overflow-y-auto p-2 md:sticky md:top-0">
          <div className="flex items-center gap-1.5 px-2 py-2 text-[12px] font-medium text-muted-foreground">
            <BookOpen className="h-3.5 w-3.5" /> 目录 · {sections.length} 节
          </div>
          <nav className="flex flex-col">
            {sections.map((s) => (
              <button
                key={s.sectionNo}
                onClick={() => (searchMode ? undefined : loadSection(s.sectionNo))}
                disabled={searchMode}
                className={cn(
                  'flex items-center justify-between gap-2 rounded-[6px] px-2.5 py-[7px] text-left text-[13px] transition-colors',
                  !searchMode && activeNo === s.sectionNo
                    ? 'bg-primary/10 font-medium text-primary'
                    : 'text-muted-foreground hover:bg-black/5 hover:text-foreground dark:hover:bg-white/5',
                  searchMode && 'cursor-default opacity-50',
                )}
              >
                <span className="truncate">
                  <span className="mr-1.5 font-mono text-[11px] opacity-60">{String(s.sectionNo).padStart(2, '0')}</span>
                  {s.title}
                </span>
                <span className="shrink-0 font-mono text-[10px] opacity-50">{s.entryCount}</span>
              </button>
            ))}
          </nav>
        </aside>

        {/* 右：条目列表 */}
        <section className="min-w-0">
          <div className="mb-2.5 flex items-baseline gap-2 px-1">
            {searchMode ? (
              <>
                <h2 className="text-[14px] font-medium">检索结果{searchKey && ` · “${searchKey}”`}</h2>
                <span className="ht-muted text-[12px]">{entries.length} 条</span>
              </>
            ) : (
              <>
                <h2 className="text-[14px] font-medium">
                  {activeSection ? `${String(activeSection.sectionNo).padStart(2, '0')} · ${activeSection.title}` : '加载中…'}
                </h2>
                <span className="ht-muted text-[12px]">{entries.length} 条</span>
              </>
            )}
          </div>

          {loading ? (
            <div className="ht-card p-8 text-center text-[13px] text-muted-foreground">加载中…</div>
          ) : entries.length === 0 ? (
            <div className="ht-card p-8 text-center text-[13px] text-muted-foreground">没有匹配的条目</div>
          ) : (
            <div className="flex flex-col gap-2">
              {entries.map((e) => (
                <Link
                  key={e.entryKey}
                  to={`/entry/${encodeURIComponent(e.entryKey)}`}
                  className="ht-card block p-4 transition-colors hover:border-primary/40"
                >
                  <div className="flex flex-wrap items-center gap-2">
                    <span className="font-mono text-[11px] text-muted-foreground/60">
                      s{String(e.sectionNo).padStart(2, '0')}e{String(e.entryNo).padStart(2, '0')}
                    </span>
                    <span className="text-[14px] font-medium">{e.title}</span>
                    {e.grade && (
                      <span className={cn('rounded border px-1.5 py-0.5 text-[10px] font-semibold', GRADE_STYLE[e.grade])}>
                        {e.grade}
                      </span>
                    )}
                    {e.scope && <span className="ht-tag">{e.scope}</span>}
                    {Boolean(e.isDispute) && <span className="text-[11px] text-amber-500">⚠ 争议</span>}
                  </div>
                  {e.plain && (
                    <p className="ht-muted mt-1.5 line-clamp-2 text-[13px] leading-relaxed">{e.plain}</p>
                  )}
                  <div className="mt-2 flex flex-wrap gap-1.5 text-[11px] text-muted-foreground">
                    <span className="rounded bg-black/5 px-1.5 py-0.5 dark:bg-white/5">钱 {e.costMoney ?? '—'}</span>
                    <span className="rounded bg-black/5 px-1.5 py-0.5 dark:bg-white/5">时间 {e.costTime ?? '—'}</span>
                    <span className="rounded bg-black/5 px-1.5 py-0.5 dark:bg-white/5">毅力 {e.costWill ?? '—'}</span>
                    <span className="rounded bg-black/5 px-1.5 py-0.5 dark:bg-white/5">收益 {e.ratio ?? '—'}</span>
                  </div>
                </Link>
              ))}
            </div>
          )}
        </section>
      </div>
    </div>
  )
}
