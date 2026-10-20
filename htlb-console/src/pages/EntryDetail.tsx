import { useEffect, useState } from 'react'
import { useNavigate, useParams, Link } from 'react-router-dom'
import { api } from '../api'

type Entry = {
  entryKey: string
  title: string
  grade?: string
  scope?: string
  costMoney?: string | number
  costTime?: string | number
  costWill?: string | number
  ratio?: string | number
  isDispute?: boolean | number
  sectionNo?: string
  sectionTitle?: string
  entryNo?: string
  plain?: string
  gain?: string
  costText?: string
  note?: string
  commitHash?: string
  syncedAt?: string
  sources?: string
}

type Source = {
  id?: number
  publisher?: string
  domain?: string
  url: string
  title?: string
  quote?: string
  citationText?: string
  verifyStatus?: string
  lastCheckedAt?: string
  lastHttpStatus?: number
}

const VERIFY_LABELS: Record<string, string> = {
  verified: '引文已核验',
  reachable: '链接可达',
  unverified: '待核验',
  broken: '链接失效',
}

function verifyLabel(s?: string) {
  return VERIFY_LABELS[s || 'unverified'] || s || '待核验'
}

export default function EntryDetail() {
  const { key } = useParams()
  const navigate = useNavigate()
  const [e, setE] = useState<Entry | null>(null)
  const [sources, setSources] = useState<Source[]>([])
  const [err, setErr] = useState('')

  useEffect(() => {
    if (!key) return
    setErr('')
    setE(null)
    setSources([])
    Promise.all([
      api('/api/htlb/entries/key/' + encodeURIComponent(key)),
      api('/api/htlb/entries/' + encodeURIComponent(key) + '/sources').catch(() => []),
    ])
      .then(([entry, src]) => {
        setE(entry)
        setSources(src || [])
      })
      .catch((x) => setErr('加载失败: ' + x.message))
  }, [key])

  const sourceItems = (() => {
    if (!e?.sources) return []
    const urlRe = /https?:\/\/[^\s<>"'）)】]+/g
    return e.sources
      .split(/；{1,2}\s*/)
      .map((seg) => {
        const urls = [...seg.matchAll(urlRe)].map((m) => m[0])
        const text = seg
          .replace(urlRe, '')
          .replace(/[<>]/g, '')
          .replace(/\s{2,}/g, ' ')
          .trim()
        return { text, urls }
      })
      .filter((i) => i.text || i.urls.length)
  })()

  if (err) return <div className="max-w-3xl mx-auto px-6 py-8 text-[13px] text-red-600">{err}</div>
  if (!e)
    return <div className="max-w-3xl mx-auto px-6 py-8 text-[13px] text-muted-foreground">加载中…</div>

  return (
    <div className="max-w-3xl mx-auto px-5 md:px-8 py-8">
      <div className="flex items-center gap-2 text-[13px] text-muted-foreground mb-4">
        <Link to="/" className="ht-link">← 回到检索</Link>
        {e.sectionNo && <span>· {e.sectionNo}. {e.sectionTitle}</span>}
      </div>

      <h2 className="text-xl font-semibold tracking-tight">{e.title}</h2>
      <div className="flex flex-wrap items-center gap-1.5 mt-3">
        {e.grade && <span className={`ht-grade ht-grade-${String(e.grade).toLowerCase()}`}>{e.grade}</span>}
        {e.scope && <span className="ht-tag">{e.scope}</span>}
        <span className="ht-tag ht-tag-cost">钱={e.costMoney}</span>
        <span className="ht-tag ht-tag-cost">时间={e.costTime}</span>
        <span className="ht-tag ht-tag-cost">毅力={e.costWill}</span>
        <span className="ht-tag">收益={e.ratio}</span>
        {e.isDispute ? <span className="ml-1 w-2 h-2 rounded-full bg-amber-500" title="争议标注" /> : null}
        <span className="ml-1 text-[11px] text-muted-foreground font-mono">
          {e.entryKey} · 收益单位随口径, 四口径不可比
        </span>
      </div>

      <div className="flex items-center gap-2 mt-5">
        <button
          className="ht-btn ht-btn-primary"
          onClick={() => navigate(`/decisions?entry=${e.entryKey}&title=${encodeURIComponent(e.title)}`)}
        >
          用这条做决策 →
        </button>
        <span className="ht-muted">把 {e.entryKey} 作为证据带入决策记录，复盘时能指回原文</span>
      </div>

      {e.plain && (
        <Section label="说人话">
          <div className="text-[14px] leading-relaxed">{e.plain}</div>
        </Section>
      )}
      {e.gain && (
        <Section label="收益 · 原始数字">
          <div className="text-[14px] leading-relaxed">{e.gain}</div>
        </Section>
      )}

      <Section label={`来源 · ${sources.length ? sources.length + ' 条结构化证据' : '每根证据线可点开'}`}>
        {sources.length ? (
          <div className="grid grid-cols-1 gap-3">
            {sources.map((s, i) => (
              <article key={s.id ?? i} className="ht-card p-3">
                <div className="flex items-center justify-between gap-2">
                  <span className="text-[13px] font-medium truncate">{s.publisher || s.domain}</span>
                  <span className={`ht-verify ht-verify-${s.verifyStatus || 'unverified'}`}>
                    {verifyLabel(s.verifyStatus)}
                  </span>
                </div>
                <a className="ht-link text-[13px] block truncate mt-1" href={s.url} target="_blank" rel="noreferrer">
                  {s.title || s.url}
                </a>
                {s.quote && !s.title?.includes(s.quote) && (
                  <p className="text-[12px] text-muted-foreground mt-1">「{s.quote}」</p>
                )}
                {!s.quote && s.citationText && s.citationText !== s.title && (
                  <p className="text-[12px] text-muted-foreground mt-1">{s.citationText}</p>
                )}
                <div className="text-[11px] text-muted-foreground mt-1.5">
                  {s.domain} · {s.lastCheckedAt ? '核验于 ' + s.lastCheckedAt : '尚未核验'}
                  {s.lastHttpStatus ? ` · HTTP ${s.lastHttpStatus}` : ''}
                </div>
              </article>
            ))}
          </div>
        ) : (
          <div className="space-y-2">
            {sourceItems.map((it, i) => (
              <div key={i} className="text-[13px]">
                {it.text && <span>{it.text} </span>}
                {it.urls.map((u, j) => (
                  <a key={j} className="ht-link" href={u} target="_blank" rel="noreferrer">
                    {u}
                  </a>
                ))}
              </div>
            ))}
          </div>
        )}
      </Section>

      {e.costText && (
        <Section label="成本">
          <div className="text-[14px] leading-relaxed">{e.costText}</div>
        </Section>
      )}
      {e.note && (
        <Section label="备注 · 适用人群/边界/例外">
          <div className="text-[14px] leading-relaxed">{e.note}</div>
        </Section>
      )}

      <div className="ht-muted mt-6 border-t border-border/50 pt-4">
        上游原文: 第 {e.sectionNo} 节第 {e.entryNo} 条 · commit{' '}
        <code>{(e.commitHash || '—').slice(0, 10)}</code> · 同步 {String(e.syncedAt || '').slice(0, 16)}
      </div>
    </div>
  )
}

function Section({ label, children }: { label: string; children: React.ReactNode }) {
  return (
    <section className="mt-6">
      <div className="text-[12px] font-semibold tracking-wide text-muted-foreground uppercase mb-2">{label}</div>
      {children}
    </section>
  )
}
