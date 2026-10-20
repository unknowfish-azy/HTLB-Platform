import { useEffect, useRef, useState } from 'react'
import { useNavigate, useSearchParams } from 'react-router-dom'
import { pageApi, api } from '../api'

type Entry = {
  id?: number
  entryKey: string
  entryNo?: string
  sectionNo?: string
  sectionTitle?: string
  title: string
  plain?: string
  grade?: string
  scope?: string
  costMoney?: string | number
  costTime?: string | number
  costWill?: string | number
  ratio?: string | number
  isDispute?: boolean | number
}

export default function Home() {
  const navigate = useNavigate()
  const [params, setParams] = useSearchParams()
  const [q, setQ] = useState(params.get('q') || '')
  const [fGrade, setFGrade] = useState('')
  const [fRatio, setFRatio] = useState('')
  const [fMoney, setFMoney] = useState('')
  const [fWill, setFWill] = useState('')
  const [fScope, setFScope] = useState('')
  const [fDispute, setFDispute] = useState(false)
  const [rows, setRows] = useState<Entry[]>([])
  const [total, setTotal] = useState(0)
  const [loading, setLoading] = useState(false)
  const [err, setErr] = useState('')

  const runSearch = async () => {
    setLoading(true)
    setErr('')
    const qs = q ? { q } : {}
    if (q) setParams({ q }, { replace: true })
    else if (params.get('q')) setParams({}, { replace: true })
    try {
      const { total: t, rows: r } = await pageApi('/api/htlb/search', {
        q,
        grade: fGrade,
        ratio: fRatio,
        costMoney: fMoney,
        costWill: fWill,
        scope: fScope,
        isDispute: fDispute ? 1 : '',
        pageNum: 1,
        pageSize: 20,
      })
      setTotal(t)
      setRows(r)
    } catch (e) {
      setErr('查询失败: ' + (e as Error).message)
    } finally {
      setLoading(false)
    }
  }

  const lucky = async () => {
    try {
      const sections = (await api('/api/htlb/sections')) || []
      if (!sections.length) return
      const s = sections[Math.floor(Math.random() * sections.length)]
      const { rows: r } = await pageApi('/api/htlb/entries', { sectionNo: s.sectionNo, pageSize: 1 })
      if (r.length) navigate('/entry/' + r[0].entryKey)
    } catch (e) {
      setErr((e as Error).message)
    }
  }

  // 挂载即查一次；过滤变化即查
  const first = useRef(true)
  useEffect(() => {
    if (first.current) {
      first.current = false
      runSearch()
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [])

  useEffect(() => {
    if (first.current) return
    const t = setTimeout(runSearch, 150)
    return () => clearTimeout(t)
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [fGrade, fRatio, fMoney, fWill, fScope, fDispute])

  return (
    <div className="max-w-4xl mx-auto px-5 md:px-8 py-8">
      <section className="mb-6">
        <h1 className="text-2xl font-semibold tracking-tight">该不该做，先查证据再花钱</h1>
        <p className="ht-muted mt-1.5">
          765 条带证据等级的生活建议 · 每条都能指回第几节第几条 · 四口径（死亡率 / 时间 / 钱 / 自由）分列，不混排
        </p>
      </section>

      <div className="ht-card p-4 mb-5">
        <div className="flex gap-2">
          <input
            className="ht-input"
            value={q}
            placeholder="试试: 被裁了 / 安全带 / 押金 / 喝酒 / 桶装水…"
            onChange={(e) => setQ(e.target.value)}
            onKeyDown={(e) => e.key === 'Enter' && runSearch()}
          />
          <button className="ht-btn ht-btn-primary shrink-0" onClick={runSearch}>
            查一查
          </button>
        </div>

        <div className="flex flex-wrap items-center gap-2 mt-3 text-[12px]">
          <span className="text-muted-foreground">过滤:</span>
          <select className="ht-input !w-auto !py-1.5" value={fGrade} onChange={(e) => setFGrade(e.target.value)}>
            <option value="">证据等级(全部)</option>
            <option value="A">A · 大型试验</option>
            <option value="B">B · 观察研究</option>
            <option value="C">C · 个案/推断</option>
          </select>
          <select className="ht-input !w-auto !py-1.5" value={fRatio} onChange={(e) => setFRatio(e.target.value)}>
            <option value="">收益(全部)</option>
            <option value="大">大</option>
            <option value="中">中</option>
            <option value="小">小</option>
          </select>
          <select className="ht-input !w-auto !py-1.5" value={fMoney} onChange={(e) => setFMoney(e.target.value)}>
            <option value="">花多少·钱(全部)</option>
            <option value="0">0 元</option>
            <option value="少">少</option>
            <option value="多">多</option>
          </select>
          <select className="ht-input !w-auto !py-1.5" value={fScope} onChange={(e) => setFScope(e.target.value)}>
            <option value="">口径(全部)</option>
            <option value="死亡率">死亡率</option>
            <option value="时间">时间</option>
            <option value="金钱">金钱</option>
            <option value="自由">自由</option>
          </select>
          <select className="ht-input !w-auto !py-1.5" value={fWill} onChange={(e) => setFWill(e.target.value)}>
            <option value="">花多少·毅力(全部)</option>
            <option value="否">否</option>
            <option value="些">些</option>
            <option value="是">是</option>
          </select>
          <label className="flex items-center gap-1.5 text-muted-foreground cursor-pointer">
            <input type="checkbox" checked={fDispute} onChange={(e) => setFDispute(e.target.checked)} />
            只看带争议标注
          </label>
          <button className="ht-btn ht-btn-ghost !py-1.5" onClick={lucky}>
            随便一条
          </button>
        </div>
      </div>

      {err && <div className="text-[13px] text-red-600 mb-3">{err}</div>}
      {!loading && rows.length === 0 && !err && (
        <div className="text-[13px] text-muted-foreground py-10 text-center">
          没查到相关条目——书里没写的东西，这里也不会编出来。
        </div>
      )}
      {total > 0 && <p className="text-[13px] text-muted-foreground mb-3">共 {total} 条命中</p>}

      <div className="grid grid-cols-1 gap-3">
        {rows.map((e) => (
          <article
            key={e.entryKey}
            className="ht-card p-4 cursor-pointer hover:border-primary/40 transition-colors"
            onClick={() => navigate('/entry/' + e.entryKey)}
          >
            <div className="flex flex-wrap items-center gap-1.5 mb-2">
              {e.grade && <span className={`ht-grade ht-grade-${e.grade.toLowerCase()}`}>{e.grade}</span>}
              {e.scope && <span className="ht-tag">{e.scope}</span>}
              <span className="ht-tag ht-tag-cost">钱={e.costMoney}</span>
              <span className="ht-tag ht-tag-cost">时间={e.costTime}</span>
              <span className="ht-tag ht-tag-cost">毅力={e.costWill}</span>
              <span className="ht-tag">收益={e.ratio}</span>
              {e.isDispute ? <span className="ml-1 w-2 h-2 rounded-full bg-amber-500" title="争议标注" /> : null}
              <span className="ml-auto text-[11px] text-muted-foreground font-mono">
                {e.sectionNo}.{e.entryNo}
              </span>
            </div>
            <h3 className="text-[15px] font-medium leading-snug">{e.title}</h3>
            {e.plain && <p className="ht-muted mt-1.5 line-clamp-2">{e.plain}</p>}
            <div className="text-[11px] text-muted-foreground mt-2">
              {e.sectionTitle} · 点击看完整证据链（收益数字 / 来源文献）
            </div>
          </article>
        ))}
      </div>
    </div>
  )
}
