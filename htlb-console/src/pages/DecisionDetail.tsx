import { useEffect, useState } from 'react'
import { useNavigate, useParams, Link } from 'react-router-dom'
import { requestApi, postApi, deleteApi, anonHeaders } from '../api'

type Evidence = { id?: number; entryKey: string; grade?: string; title?: string }
type Review = {
  actualCost: number | null
  actualBenefit: number | null
  outcome: string
  satisfaction: number
  note: string
  reviewedAt?: string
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
  if (v === null || v === undefined || v === '') return '—'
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

function Label({ text, children }: { text: string; children: React.ReactNode }) {
  return (
    <label className="block">
      <span className="block text-[12px] text-muted-foreground mb-1">{text}</span>
      {children}
    </label>
  )
}
