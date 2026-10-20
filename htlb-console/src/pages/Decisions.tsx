import { useEffect, useState } from 'react'
import { useNavigate, useSearchParams, Link } from 'react-router-dom'
import { requestApi, postApi, anonHeaders } from '../api'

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
}

function money(v: number | null | undefined) {
  if (v === null || v === undefined) return '—'
  return Number(v).toLocaleString('zh-CN', { maximumFractionDigits: 2 })
}

function isDue(d: Decision) {
  return d.status !== 'reviewed' && d.reviewAt && d.reviewAt <= new Date().toISOString().slice(0, 10)
}

function defaultReview() {
  const d = new Date()
  d.setDate(d.getDate() + 30)
  return d.toISOString().slice(0, 10)
}

export default function Decisions() {
  const navigate = useNavigate()
  const [params] = useSearchParams()
  const [rows, setRows] = useState<Decision[]>([])
  const [loading, setLoading] = useState(false)
  const [saving, setSaving] = useState(false)
  const [err, setErr] = useState('')
  const [listErr, setListErr] = useState('')

  const [form, setForm] = useState({
    question: '',
    contextText: '',
    chosenOption: '',
    expectedCost: null as number | null,
    expectedBenefit: null as number | null,
    confidence: 60,
    reviewAt: defaultReview(),
  })
  const [evidenceKeys, setEvidenceKeys] = useState(
    typeof params.get('entry') === 'string' ? (params.get('entry') as string) : '',
  )

  const set = (k: keyof typeof form, v: unknown) => setForm((f) => ({ ...f, [k]: v }))

  const loadList = async () => {
    setLoading(true)
    setListErr('')
    try {
      const r = (await requestApi('/api/htlb/decisions', { headers: anonHeaders(), params: { limit: 50 } })) || []
      setRows(Array.isArray(r) ? r : [])
    } catch (x) {
      setListErr('加载失败：' + (x as Error).message)
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    loadList()
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [])

  const create = async () => {
    setErr('')
    setSaving(true)
    try {
      const entryKeys = evidenceKeys
        .split(/[,，\s]+/)
        .map((s) => s.trim())
        .filter(Boolean)
      const payload = {
        ...form,
        expectedCost: form.expectedCost === null ? null : form.expectedCost,
        expectedBenefit: form.expectedBenefit === null ? null : form.expectedBenefit,
        entryKeys,
      }
      const created = (await postApi('/api/htlb/decisions', payload, anonHeaders())) as Decision
      navigate('/decisions/' + created.id)
    } catch (x) {
      setErr('保存失败：' + (x as Error).message)
    } finally {
      setSaving(false)
    }
  }

  return (
    <div className="max-w-5xl mx-auto px-5 md:px-8 py-8">
      <div className="flex items-start justify-between gap-4 mb-6">
        <div>
          <h1 className="text-xl font-semibold tracking-tight">决策记录</h1>
          <p className="ht-muted mt-1">
            把“当时为什么这么选”写下来。预期成本/收益、证据、复盘日期都留在同一条记录里。
          </p>
        </div>
        <Link to="/calc" className="ht-btn ht-btn-ghost shrink-0">
          先算一笔账 →
        </Link>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-5">
        <section className="ht-card p-5">
          <h2 className="text-[15px] font-semibold mb-4">新建决策</h2>
          <form
            className="space-y-3"
            onSubmit={(e) => {
              e.preventDefault()
              create()
            }}
          >
            <Label text="要决定什么？">
              <textarea
                className="ht-input"
                rows={2}
                required
                value={form.question}
                placeholder="例：要不要花 3000 元报一个健身私教课？"
                onChange={(e) => set('question', e.target.value)}
              />
            </Label>
            <Label text="背景 / 约束">
              <textarea
                className="ht-input"
                rows={3}
                value={form.contextText}
                placeholder="收入、时间、家庭情况、已经试过什么……"
                onChange={(e) => set('contextText', e.target.value)}
              />
            </Label>
            <Label text="我倾向的选择">
              <input
                className="ht-input"
                required
                value={form.chosenOption}
                placeholder="例：先买 10 节课试试"
                onChange={(e) => set('chosenOption', e.target.value)}
              />
            </Label>
            <div className="grid grid-cols-2 gap-3">
              <Label text="预期成本（元）">
                <input
                  className="ht-input"
                  type="number"
                  min={0}
                  step="0.01"
                  value={form.expectedCost ?? ''}
                  onChange={(e) => set('expectedCost', e.target.value === '' ? null : Number(e.target.value))}
                />
              </Label>
              <Label text="预期收益（元）">
                <input
                  className="ht-input"
                  type="number"
                  min={0}
                  step="0.01"
                  value={form.expectedBenefit ?? ''}
                  onChange={(e) => set('expectedBenefit', e.target.value === '' ? null : Number(e.target.value))}
                />
              </Label>
            </div>
            <Label text={`信心 ${form.confidence} / 100`}>
              <input
                className="w-full"
                type="range"
                min={0}
                max={100}
                value={form.confidence}
                onChange={(e) => set('confidence', Number(e.target.value))}
              />
            </Label>
            <div className="grid grid-cols-2 gap-3">
              <Label text="复盘日期">
                <input
                  className="ht-input"
                  type="date"
                  value={form.reviewAt}
                  onChange={(e) => set('reviewAt', e.target.value)}
                />
              </Label>
              <Label text="关联证据 entryKey">
                <input
                  className="ht-input"
                  value={evidenceKeys}
                  placeholder="s01e01, s07e01"
                  onChange={(e) => setEvidenceKeys(e.target.value)}
                />
              </Label>
            </div>
            {params.get('title') && (
              <p className="ht-muted">已带入：{params.get('entry')} · {params.get('title')}</p>
            )}
            <div className="flex items-center gap-3 pt-1">
              <button className="ht-btn ht-btn-primary" type="submit" disabled={saving}>
                {saving ? '保存中…' : '保存决策'}
              </button>
              <span className="ht-muted">匿名记录，只存在当前浏览器标识下</span>
            </div>
            {err && <div className="text-[13px] text-red-600">{err}</div>}
          </form>
        </section>

        <section className="ht-card p-5">
          <div className="flex items-center justify-between mb-4">
            <h2 className="text-[15px] font-semibold">我的记录</h2>
            <button className="ht-btn ht-btn-ghost !py-1.5" onClick={loadList}>
              刷新
            </button>
          </div>
          {loading && <div className="ht-muted py-6 text-center">加载中…</div>}
          {!loading && !rows.length && (
            <div className="ht-muted py-6 text-center">还没有记录。先从一个真实的小决定开始，比收藏一堆建议更有用。</div>
          )}
          {rows.map((d) => (
            <article
              key={d.id}
              className="ht-card !shadow-none p-3 mb-2.5 cursor-pointer hover:border-primary/40 transition-colors"
              onClick={() => navigate('/decisions/' + d.id)}
            >
              <div className="flex items-center gap-2 mb-1">
                <span className={`ht-status ${d.status === 'reviewed' ? 'ht-status-reviewed' : 'ht-status-pending'}`}>
                  {d.status === 'reviewed' ? '已复盘' : '待复盘'}
                </span>
                {isDue(d) && <span className="text-[11px] text-amber-600 font-medium">到复盘日了</span>}
                <span className="ml-auto text-[11px] text-muted-foreground">{String(d.createdAt || '').slice(0, 10)}</span>
              </div>
              <h3 className="text-[14px] font-medium leading-snug">{d.question}</h3>
              {d.chosenOption && <p className="ht-muted mt-1">→ {d.chosenOption}</p>}
              <div className="flex flex-wrap gap-2 mt-2 text-[11px] text-muted-foreground">
                {d.expectedCost !== null && <span>成本 {money(d.expectedCost)}</span>}
                {d.expectedBenefit !== null && <span>收益 {money(d.expectedBenefit)}</span>}
                <span>信心 {d.confidence}</span>
                {d.reviewAt && <span>复盘 {d.reviewAt}</span>}
              </div>
            </article>
          ))}
          {listErr && <div className="text-[13px] text-red-600 mt-2">{listErr}</div>}
        </section>
      </div>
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
