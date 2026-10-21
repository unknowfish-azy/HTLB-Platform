import { useEffect, useState } from 'react'
import { useNavigate, useParams, Link } from 'react-router-dom'
import { FileText, ChevronDown, ChevronRight } from 'lucide-react'
import { requestApi, postApi, deleteApi, anonHeaders } from '../api'
import { cn } from '../lib/utils'

type Evidence = {
  id?: number
  entryKey: string
  grade?: string
  title?: string
  sectionNo?: number
  entryNo?: number
  stance?: string
  weight?: number
  note?: string
}
type Review = {
  actualCost: number | null
  actualBenefit: number | null
  outcome: string
  satisfaction: number
  note: string
  reviewedAt?: string
}
type SourceView = {
  url?: string
  title?: string
  publisher?: string
  domain?: string
  docType?: string
  verifyStatus?: string
  locator?: string
  effectiveDate?: string
}
type Decision = {
  id: number
  question: string
  contextText?: string
  chosenOption?: string
  expectedCost: number | null
  expectedBenefit: number | null
  confidence: number
  reviewAt?: string
  status?: string
  createdAt?: string
  updatedAt?: string
  evidence?: Evidence[]
  review?: Review & { reviewedAt?: string }
}

const OUTCOMES: Record<string, string> = {
  better: '比预期好',
  as_expected: '符合预期',
  worse: '比预期差',
  mixed: '有好有坏',
}

function money(v: number | null | undefined) {
  if (v === null || v === undefined) return '—'
  return Number(v).toLocaleString('zh-CN', { maximumFractionDigits: 2 })
}

function outcomeLabel(v?: string) {
  return OUTCOMES[v || ''] || v || '—'
}

export default function DecisionDetail() {
  const { id } = useParams()
  const navigate = useNavigate()
  const [d, setD] = useState<Decision | null>(null)
  const [loading, setLoading] = useState(true)
  const [saving, setSaving] = useState(false)
  const [err, setErr] = useState('')
  const [reviewErr, setReviewErr] = useState('')
  const [review, setReview] = useState<Review>({
    actualCost: null,
    actualBenefit: null,
    outcome: 'as_expected',
    satisfaction: 60,
    note: '',
  })
  // 决策链「原始文献」懒加载：entryKey → 来源列表
  const [srcMap, setSrcMap] = useState<Record<string, { state: 'loading' | 'done' | 'error'; list?: SourceView[]; err?: string }>>({})
  const [openSrc, setOpenSrc] = useState<Record<string, boolean>>({})

  const isDue =
    !!d && d.status !== 'reviewed' && !!d.reviewAt && d.reviewAt <= new Date().toISOString().slice(0, 10)

  const load = async (decId: string) => {
    setLoading(true)
    setErr('')
    try {
      const data = (await requestApi('/api/htlb/decisions/' + decId, { headers: anonHeaders() })) as Decision
      setD(data)
      if (data.review) {
        setReview({
          actualCost: data.review.actualCost,
          actualBenefit: data.review.actualBenefit,
          outcome: data.review.outcome || 'as_expected',
          satisfaction: data.review.satisfaction ?? 60,
          note: data.review.note || '',
        })
      }
    } catch (x) {
      setErr('加载失败：' + (x as Error).message)
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    if (id) load(id)
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [id])

  const submitReview = async () => {
    if (!d) return
    setReviewErr('')
    setSaving(true)
    try {
      const updated = (await postApi(
        '/api/htlb/decisions/' + d.id + '/review',
        review,
        anonHeaders(),
      )) as Decision
      setD(updated)
    } catch (x) {
      setReviewErr('保存失败：' + (x as Error).message)
    } finally {
      setSaving(false)
    }
  }

  const remove = async () => {
    if (!d) return
    if (!confirm('确定删除这条决策记录？删除后不可恢复。')) return
    try {
      await deleteApi('/api/htlb/decisions/' + d.id, anonHeaders())
      navigate('/decisions')
    } catch (x) {
      setErr('删除失败：' + (x as Error).message)
    }
  }

  if (err) return <div className="max-w-4xl mx-auto px-6 py-8 text-[13px] text-red-600">{err}</div>
  if (loading || !d)
    return <div className="max-w-4xl mx-auto px-6 py-8 text-[13px] text-muted-foreground">加载中…</div>

  const setR = (k: keyof Review, v: unknown) => setReview((r) => ({ ...r, [k]: v }))

  const toggleSources = async (entryKey: string) => {
    const open = !openSrc[entryKey]
    setOpenSrc((m) => ({ ...m, [entryKey]: open }))
    if (!open || srcMap[entryKey]) return
    setSrcMap((m) => ({ ...m, [entryKey]: { state: 'loading' } }))
    try {
      const list = (await requestApi(`/api/htlb/entries/${entryKey}/sources`)) as SourceView[] | null
      setSrcMap((m) => ({ ...m, [entryKey]: { state: 'done', list: Array.isArray(list) ? list : [] } }))
    } catch (x) {
      setSrcMap((m) => ({ ...m, [entryKey]: { state: 'error', err: (x as Error).message } }))
    }
  }

  return (
    <div className="max-w-5xl mx-auto px-5 md:px-8 py-8">
      <div className="flex items-center gap-2 text-[13px] text-muted-foreground mb-4">
        <Link to="/decisions" className="ht-link">← 决策记录</Link>
        <span>· #{d.id}</span>
      </div>

      <div className="flex items-start justify-between gap-4 mb-6">
        <div>
          <h1 className="text-xl font-semibold tracking-tight">{d.question}</h1>
          {d.contextText && <p className="ht-muted mt-1.5">{d.contextText}</p>}
        </div>
        <div className="flex items-center gap-2 shrink-0">
          <span className={`ht-status ${d.status === 'reviewed' ? 'ht-status-reviewed' : 'ht-status-pending'}`}>
            {d.status === 'reviewed' ? '已复盘' : '待复盘'}
          </span>
          {isDue && <span className="text-[11px] text-amber-600 font-medium">到复盘日了</span>}
          <button className="ht-btn ht-btn-danger !py-1.5" onClick={remove}>
            删除
          </button>
        </div>
      </div>

      {/* 决策链：问题 → 证据条目（→ 原始文献）→ 选择+成本 → 收益 → 复盘 */}
      <section className="ht-card mb-5 p-5">
        <div className="mb-4 flex items-baseline justify-between gap-3">
          <h2 className="text-[15px] font-semibold">决策链</h2>
          <span className="text-[11px] text-muted-foreground">问题 → 证据 → 选择 → 收益 → 复盘</span>
        </div>
        <div className="relative ml-[7px] space-y-5 border-l border-border/60">
          <ChainNode dot="bg-primary" label="问题">
            <p className="text-[14px] font-medium leading-snug">{d.question}</p>
            {d.contextText && <p className="ht-muted mt-1">{d.contextText}</p>}
            <div className="mt-1.5 flex items-center gap-2">
              <div className="h-1.5 w-28 overflow-hidden rounded-full bg-black/10 dark:bg-white/10">
                <div className="h-full rounded-full bg-primary" style={{ width: `${d.confidence}%` }} />
              </div>
              <span className="text-[11px] text-muted-foreground">当时信心 {d.confidence}/100</span>
            </div>
          </ChainNode>

          <ChainNode dot="bg-sky-500 dark:bg-sky-400" label={`证据条目（${d.evidence?.length || 0}）`}>
            {!d.evidence?.length ? (
              <p className="ht-muted">没有关联条目——这条决策没有书内证据支撑，复盘时值得留意。</p>
            ) : (
              <div className="space-y-2">
                {d.evidence.map((ev) => (
                  <div key={ev.entryKey} className="ht-card !shadow-none p-2.5">
                    <div className="flex items-center gap-2">
                      {ev.grade && <span className={`ht-grade ht-grade-${String(ev.grade).toLowerCase()}`}>{ev.grade}</span>}
                      <Link to={'/entry/' + ev.entryKey} className="truncate text-[13px] font-medium hover:underline">
                        {ev.title || ev.entryKey}
                      </Link>
                      <span className="ml-auto shrink-0 text-[11px] text-muted-foreground">
                        {ev.sectionNo != null && ev.entryNo != null && (
                          <>第{ev.sectionNo}节第{ev.entryNo}条 · </>
                        )}
                        <span className="font-mono">{ev.entryKey}</span>
                      </span>
                    </div>
                    {ev.note && <p className="ht-muted mt-1">{ev.note}</p>}
                    <button
                      className="mt-1.5 inline-flex items-center gap-1 text-[11px] text-muted-foreground hover:text-foreground"
                      onClick={() => toggleSources(ev.entryKey)}
                    >
                      <FileText size={11} />
                      原始文献
                      {openSrc[ev.entryKey] ? <ChevronDown size={11} /> : <ChevronRight size={11} />}
                    </button>
                    {openSrc[ev.entryKey] && <SourceList state={srcMap[ev.entryKey]} />}
                  </div>
                ))}
              </div>
            )}
          </ChainNode>

          <ChainNode dot="bg-primary" label="选择">
            <div className="flex flex-wrap items-center gap-2">
              <span className="text-[14px] font-medium">{d.chosenOption || '—'}</span>
              {d.expectedCost !== null && <span className="ht-tag">预期成本 {money(d.expectedCost)} 元</span>}
            </div>
          </ChainNode>

          <ChainNode dot="bg-emerald-500 dark:bg-emerald-400" label="收益">
            <div className="flex flex-wrap items-center gap-2">
              <span className="ht-tag">预期收益 {money(d.expectedBenefit)} 元</span>
              {d.review?.actualBenefit != null && (
                <span className="ht-tag">实际收益 {money(d.review.actualBenefit)} 元</span>
              )}
              {d.review?.actualBenefit != null && d.expectedBenefit !== null &&
                (() => {
                  const diff = d.review!.actualBenefit! - d.expectedBenefit!
                  return (
                    <span
                      className={cn(
                        'text-[11px] font-medium',
                        diff >= 0 ? 'text-emerald-600 dark:text-emerald-400' : 'text-red-600 dark:text-red-400',
                      )}
                    >
                      {diff >= 0 ? '+' : ''}
                      {money(diff)} vs 预期
                    </span>
                  )
                })()}
            </div>
          </ChainNode>

          <ChainNode
            dot={d.status === 'reviewed' ? 'bg-emerald-500 dark:bg-emerald-400' : 'bg-amber-500 dark:bg-amber-400'}
            label="复盘"
          >
            {d.review ? (
              <div className="flex flex-wrap items-center gap-2 text-[13px]">
                <span className="font-medium">{outcomeLabel(d.review.outcome)}</span>
                <span className="ht-muted">满意度 {d.review.satisfaction}/100</span>
                {d.review.reviewedAt && <span className="ht-muted">· 复盘于 {d.review.reviewedAt}</span>}
              </div>
            ) : (
              <div className="flex flex-wrap items-center gap-2 text-[13px]">
                <span className="ht-muted">复盘日期 {d.reviewAt || '未设置'}</span>
                {isDue && <span className="text-[11px] font-medium text-amber-600">到复盘日了，在右侧填写复盘</span>}
              </div>
            )}
          </ChainNode>
        </div>
      </section>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-5">
        <section className="ht-card p-5">
          <h2 className="text-[15px] font-semibold mb-4">当时的选择</h2>
          <div className="ht-card !shadow-none p-3 mb-4">
            <div className="text-[11px] text-muted-foreground mb-1">选定方案</div>
            <div className="text-[14px] font-medium">{d.chosenOption || '—'}</div>
          </div>

          <div className="grid grid-cols-2 gap-2.5">
            <KV k="预期成本" v={money(d.expectedCost)} />
            <KV k="预期收益" v={money(d.expectedBenefit)} />
            <KV k="信心" v={`${d.confidence} / 100`} />
            <KV k="复盘日期" v={d.reviewAt || '未设置'} />
            <KV k="建立时间" v={String(d.createdAt || '').slice(0, 16)} />
            <KV k="最近更新" v={String(d.updatedAt || '').slice(0, 16)} />
          </div>

          <h3 className="text-[13px] font-semibold mt-5 mb-2">引用证据</h3>
          {!d.evidence || !d.evidence.length ? (
            <div className="ht-muted text-center py-4">
              没有关联条目。可以回到检索页，在条目详情点“用这条做决策”。
            </div>
          ) : (
            <div className="space-y-2">
              {d.evidence.map((ev) => (
                <Link key={ev.entryKey} to={'/entry/' + ev.entryKey} className="flex items-center gap-2 ht-card !shadow-none p-2.5 hover:border-primary/40 transition-colors">
                  {ev.grade && <span className={`ht-grade ht-grade-${String(ev.grade).toLowerCase()}`}>{ev.grade}</span>}
                  <span className="text-[13px] flex-1 truncate">{ev.title}</span>
                  <span className="text-[11px] text-muted-foreground font-mono">{ev.entryKey}</span>
                </Link>
              ))}
            </div>
          )}
        </section>

        <section className="ht-card p-5">
          <h2 className="text-[15px] font-semibold mb-4">{d.review ? '复盘' : '到点复盘'}</h2>
          {d.review && (
            <div className="mb-5">
              <div className="grid grid-cols-2 gap-2.5">
                <KV k="实际成本" v={money(d.review.actualCost)} />
                <KV k="实际收益" v={money(d.review.actualBenefit)} />
                <KV k="结果" v={outcomeLabel(d.review.outcome)} />
                <KV k="满意度" v={`${d.review.satisfaction} / 100`} />
              </div>
              {d.review.note && <p className="ht-muted mt-3">{d.review.note}</p>}
              <p className="ht-muted mt-2">复盘于 {d.review.reviewedAt}</p>
            </div>
          )}

          <h3 className="text-[13px] font-semibold mb-3">{d.review ? '更新复盘' : '填写复盘'}</h3>
          <form
            className="space-y-3"
            onSubmit={(e) => {
              e.preventDefault()
              submitReview()
            }}
          >
            <div className="grid grid-cols-2 gap-3">
              <Label text="实际成本（元）">
                <input
                  className="ht-input"
                  type="number"
                  min={0}
                  step="0.01"
                  value={review.actualCost ?? ''}
                  onChange={(e) => setR('actualCost', e.target.value === '' ? null : Number(e.target.value))}
                />
              </Label>
              <Label text="实际收益（元）">
                <input
                  className="ht-input"
                  type="number"
                  min={0}
                  step="0.01"
                  value={review.actualBenefit ?? ''}
                  onChange={(e) => setR('actualBenefit', e.target.value === '' ? null : Number(e.target.value))}
                />
              </Label>
            </div>
            <Label text="结果">
              <select className="ht-input" value={review.outcome} onChange={(e) => setR('outcome', e.target.value)}>
                <option value="better">比预期好</option>
                <option value="as_expected">符合预期</option>
                <option value="worse">比预期差</option>
                <option value="mixed">有好有坏</option>
              </select>
            </Label>
            <Label text={`满意度 ${review.satisfaction} / 100`}>
              <input
                className="w-full"
                type="range"
                min={0}
                max={100}
                value={review.satisfaction}
                onChange={(e) => setR('satisfaction', Number(e.target.value))}
              />
            </Label>
            <Label text="复盘笔记">
              <textarea
                className="ht-input"
                rows={4}
                placeholder="实际发生了什么？下次会改哪一步？"
                value={review.note}
                onChange={(e) => setR('note', e.target.value)}
              />
            </Label>
            <button className="ht-btn ht-btn-primary" type="submit" disabled={saving}>
              {saving ? '保存中…' : '保存复盘'}
            </button>
            {reviewErr && <div className="text-[13px] text-red-600">{reviewErr}</div>}
          </form>
        </section>
      </div>
    </div>
  )
}

function KV({ k, v }: { k: string; v: React.ReactNode }) {
  return (
    <div className="ht-kv">
      <span>{k}</span>
      <strong>{v}</strong>
    </div>
  )
}

/** 决策链节点：竖向导轨上的圆点 + 标签 + 内容 */
function ChainNode({ dot, label, children }: { dot: string; label: string; children: React.ReactNode }) {
  return (
    <div className="relative pl-5">
      <span className={cn('absolute -left-[7.5px] top-0.5 h-3.5 w-3.5 rounded-full border-2 border-background', dot)} />
      <div className="mb-1.5 text-[11px] font-medium text-muted-foreground/80">{label}</div>
      {children}
    </div>
  )
}

/** 证据条目的原始文献列表（懒加载结果） */
function SourceList({
  state,
}: {
  state?: { state: 'loading' | 'done' | 'error'; list?: SourceView[]; err?: string }
}) {
  if (!state || state.state === 'loading') return <div className="ht-muted mt-2 text-[12px]">加载来源中…</div>
  if (state.state === 'error') return <div className="mt-2 text-[12px] text-red-600">来源加载失败：{state.err}</div>
  if (!state.list?.length) return <div className="ht-muted mt-2 text-[12px]">该书条目没有登记结构化来源。</div>
  return (
    <div className="mt-2 space-y-1.5 border-t border-border/40 pt-2">
      {state.list.slice(0, 5).map((s, i) => (
        <div key={i} className="text-[12px] leading-relaxed">
          <div className="flex items-center gap-1.5">
            {s.verifyStatus && (
              <span
                className={cn(
                  'inline-block h-1.5 w-1.5 shrink-0 rounded-full',
                  s.verifyStatus === 'verified'
                    ? 'bg-emerald-500'
                    : s.verifyStatus === 'reachable'
                      ? 'bg-sky-500'
                      : s.verifyStatus === 'broken'
                        ? 'bg-red-500'
                        : 'bg-zinc-400',
                )}
              />
            )}
            {s.url ? (
              <a href={s.url} target="_blank" rel="noreferrer" className="truncate hover:underline">
                {s.title || s.url}
              </a>
            ) : (
              <span className="truncate">{s.title || s.domain}</span>
            )}
          </div>
          <div className="text-[11px] text-muted-foreground">
            {[s.publisher, s.docType, s.locator, s.verifyStatus].filter(Boolean).join(' · ')}
          </div>
        </div>
      ))}
      {state.list.length > 5 && <div className="text-[11px] text-muted-foreground">…共 {state.list.length} 条来源</div>}
    </div>
  )
}

function Label({ text, children }: { text: string; children: React.ReactNode }) {
  return (
    <label className="block">
      <span className="block text-[12px] text-muted-foreground mb-1">{text}</span>
      {children}
    </label>
  )
}
