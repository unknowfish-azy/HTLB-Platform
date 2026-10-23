import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { api, requestApi } from '../api'

type Source = {
  id: number
  title?: string
  url: string
  publisher?: string
  domain?: string
  entryCount?: number
  lastCheckedAt?: string
  lastHttpStatus?: number
}

type Change = {
  id: number
  severity?: string
  status?: string
  createdAt?: string
  sourcePublisher?: string
  sourceTitle?: string
  sourceUrl?: string
  summary?: string
  affectedEntryKeys?: string
  reviewedAt?: string
}

type DiffSegment = { t: 'eq' | 'del' | 'add'; v: string }

type DiffBlock =
  | { type: 'equal'; text: string }
  | { type: 'del'; text: string }
  | { type: 'add'; text: string }
  | { type: 'mod'; segments: DiffSegment[] }

type DiffResp = {
  available: boolean
  reason?: string
  note?: string
  mode?: string
  truncated?: boolean
  stats?: { added: number; removed: number; unchanged: number; modified: number }
  blocks?: DiffBlock[]
  oldFetchedAt?: string
  newFetchedAt?: string
  oldSource?: string
  newSource?: string
}

function sourceLabel(s: Source) {
  if (s.lastHttpStatus) return 'HTTP ' + s.lastHttpStatus
  return s.lastCheckedAt ? '抓取失败' : '未检查'
}
function sourceClass(s: Source) {
  if (s.lastHttpStatus && s.lastHttpStatus >= 200 && s.lastHttpStatus < 300) return 'ht-verify-reachable'
  if ((s.lastCheckedAt && !s.lastHttpStatus) || (s.lastHttpStatus && s.lastHttpStatus >= 400)) return 'ht-verify-broken'
  return 'ht-verify-unverified'
}
function affectedKeys(c: Change) {
  return (c.affectedEntryKeys || '').split(',').map((s) => s.trim()).filter(Boolean)
}
const severityLabel = (v?: string) => ({ high: '高', medium: '中', low: '低' }[v || ''] || v || '')
const changeStatusLabel = (v?: string) => ({ pending: '待复核', confirmed: '已确认', dismissed: '已忽略' }[v || ''] || v || '')

export default function Radar() {
  const [sources, setSources] = useState<Source[]>([])
  const [changes, setChanges] = useState<Change[]>([])
  const [pendingTotal, setPendingTotal] = useState(0)
  const [changeStatus, setChangeStatus] = useState('pending')
  const [checking, setChecking] = useState(false)
  const [err, setErr] = useState('')
  const [checkMsg, setCheckMsg] = useState('')
  const [radarToken, setRadarToken] = useState(localStorage.getItem('htlb_radar_token') || '')
  const [diffOpen, setDiffOpen] = useState<number | null>(null)
  const [diffs, setDiffs] = useState<Record<number, DiffResp>>({})
  const [diffLoading, setDiffLoading] = useState(false)
  const [diffErr, setDiffErr] = useState('')
  const [browser, setBrowser] = useState<{
    enabled?: boolean
    running?: boolean
    ready?: boolean
    package?: string
    last_error?: string
  } | null>(null)
  const [probing, setProbing] = useState(false)
  const [probeMsg, setProbeMsg] = useState('')

  const reachableCount = sources.filter((s) => s.lastHttpStatus && s.lastHttpStatus >= 200 && s.lastHttpStatus < 300).length
  const brokenCount = sources.filter(
    (s) => (s.lastCheckedAt && !s.lastHttpStatus) || (s.lastHttpStatus && s.lastHttpStatus >= 400),
  ).length

  const authHeaders = (): Record<string, string> => (radarToken ? { 'X-Radar-Token': radarToken } : {})

  const loadSources = async () => {
    setSources((await api('/api/htlb/radar/sources')) || [])
  }
  const loadChanges = async () => {
    const p = changeStatus ? { status: changeStatus } : {}
    setChanges((await api('/api/htlb/radar/changes', p)) || [])
  }
  const loadPendingCount = async () => {
    const pending = (await api('/api/htlb/radar/changes', { status: 'pending' })) || []
    setPendingTotal(pending.length)
  }
  const loadAll = async () => {
    setErr('')
    try {
      await Promise.all([loadSources(), loadChanges(), loadPendingCount(), loadBrowserStatus()])
    } catch (x) {
      setErr('加载失败：' + (x as Error).message)
    }
  }

  const loadBrowserStatus = async () => {
    try {
      setBrowser((await api('/api/htlb/radar/browser/status')) as typeof browser)
    } catch {
      setBrowser(null)
    }
  }

  const probeBrowser = async () => {
    setProbing(true)
    setProbeMsg('')
    try {
      const r = (await api('/api/htlb/radar/browser/probe')) as {
        ok?: boolean
        reason?: string
        sample?: string
        browser?: typeof browser
      } | null
      setBrowser(r?.browser ?? null)
      if (r?.ok) {
        setProbeMsg('连通正常：浏览器已就绪')
      } else {
        setProbeMsg(r?.reason || '自检未通过')
      }
    } catch (x) {
      setProbeMsg((x as Error).message)
    } finally {
      setProbing(false)
    }
  }

  useEffect(() => {
    loadAll()
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [])

  useEffect(() => {
    loadChanges()
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [changeStatus])

  const checkNow = async () => {
    setChecking(true)
    setCheckMsg('')
    setErr('')
    try {
      const summary = (await requestApi('/api/htlb/radar/check', {
        method: 'POST',
        params: { limit: 3 },
        headers: authHeaders(),
      })) as { checked: number; changed: number; failed: number }
      setCheckMsg(`检查 ${summary.checked} 个来源：${summary.changed} 个内容变化，${summary.failed} 个失败。`)
      await loadAll()
    } catch (x) {
      setErr('检查失败：' + (x as Error).message)
    } finally {
      setChecking(false)
    }
  }

  const review = async (c: Change, status: string) => {
    try {
      await requestApi(`/api/htlb/radar/changes/${c.id}/review`, {
        method: 'POST',
        params: { status },
        headers: authHeaders(),
      })
      await Promise.all([loadChanges(), loadPendingCount()])
    } catch (x) {
      setErr('复核失败：' + (x as Error).message)
    }
  }

  const toggleDiff = async (c: Change) => {
    if (diffOpen === c.id) {
      setDiffOpen(null)
      return
    }
    setDiffOpen(c.id)
    setDiffErr('')
    if (diffs[c.id]) return
    setDiffLoading(true)
    try {
      const resp = (await api(`/api/htlb/radar/changes/${c.id}/diff`)) as DiffResp | null
      setDiffs((m) => ({ ...m, [c.id]: resp || { available: false, reason: '服务未返回差异数据' } }))
    } catch (x) {
      setDiffErr('差异加载失败：' + (x as Error).message)
    } finally {
      setDiffLoading(false)
    }
  }

  const saveToken = () => {
    if (radarToken) localStorage.setItem('htlb_radar_token', radarToken)
    else localStorage.removeItem('htlb_radar_token')
  }

  return (
    <div className="max-w-5xl mx-auto px-5 md:px-8 py-8">
      <div className="flex items-start justify-between gap-4 mb-6">
        <div>
          <h1 className="text-xl font-semibold tracking-tight">时效雷达</h1>
          <p className="ht-muted mt-1">
            20 个高频官方来源按各自频率抓取。正文哈希变化会生成待复核事件，并把受影响条目列出来。
          </p>
        </div>
        <button className="ht-btn ht-btn-primary shrink-0" disabled={checking} onClick={checkNow}>
          {checking ? '检查中…' : '检查到期来源'}
        </button>
      </div>

      <div className="grid grid-cols-2 md:grid-cols-5 gap-3 mb-5">
        <Stat v={sources.length} k="雷达来源" />
        <Stat v={pendingTotal} k="待复核变更" />
        <Stat v={reachableCount} k="来源可达" />
        <Stat v={brokenCount} k="抓取失败" />
        {/* 浏览器 MCP 连接器：SPA 空壳站点的兜底抓取能力 */}
        <div className="ht-card p-4">
          <div className="flex items-center justify-between">
            <span className="ht-muted">浏览器 MCP（SPA 兜底）</span>
            <button
              onClick={probeBrowser}
              disabled={probing}
              className="text-[10px] underline decoration-dotted underline-offset-2 hover:text-foreground disabled:opacity-50"
            >
              {probing ? '自检中…' : '自检'}
            </button>
          </div>
          <div className="mt-1 text-[15px] font-semibold">
            {browser?.ready ? '已就绪' : browser?.enabled ? '待唤醒' : '未启用'}
          </div>
          {(probeMsg || browser?.last_error) && (
            <div className="mt-1 line-clamp-2 text-[11px] leading-snug text-muted-foreground/80">
              {probeMsg || browser?.last_error}
            </div>
          )}
        </div>
      </div>

      {checkMsg && <div className="ht-card !shadow-none p-3 mb-3 text-[13px]">{checkMsg}</div>}
      {err && <div className="text-[13px] text-red-600 mb-3">{err}</div>}

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-5">
        <section className="ht-card p-5 min-w-0">
          <div className="flex items-center justify-between mb-3">
            <h2 className="text-[15px] font-semibold">来源</h2>
            <span className="ht-muted">每域名最多 2 个，避免单一站点刷屏</span>
          </div>
          <div className="overflow-x-auto overflow-y-auto max-h-[65vh] ht-scroll">
            <table className="min-w-[420px] w-full text-[13px]">
              <thead>
                <tr className="text-left text-muted-foreground border-b border-border/50">
                  <th className="py-2 pr-2 font-medium">来源</th>
                  <th className="py-2 pr-2 font-medium">状态</th>
                  <th className="py-2 pr-2 font-medium">条目</th>
                  <th className="py-2 font-medium">最后检查</th>
                </tr>
              </thead>
              <tbody>
                {sources.map((s) => (
                  <tr key={s.id} className="border-b border-border/40">
                    <td className="py-2 pr-2">
                      <a className="ht-link block truncate max-w-[180px]" href={s.url} target="_blank" rel="noreferrer">
                        {s.title || s.url}
                      </a>
                      <div className="text-[11px] text-muted-foreground">
                        {s.publisher} · {s.domain}
                      </div>
                    </td>
                    <td className="py-2 pr-2">
                      <span className={`ht-verify ${sourceClass(s)}`}>{sourceLabel(s)}</span>
                    </td>
                    <td className="py-2 pr-2">{s.entryCount}</td>
                    <td className="py-2 whitespace-nowrap text-[12px] text-muted-foreground">{s.lastCheckedAt || '未检查'}</td>
                  </tr>
                ))}
              </tbody>
            </table>
            {!sources.length && <div className="ht-muted text-center py-6">还没有雷达来源。</div>}
          </div>
        </section>

        <section className="ht-card p-5 min-w-0">
          <div className="flex items-center justify-between mb-3">
            <h2 className="text-[15px] font-semibold">变更事件</h2>
            <select className="ht-input !w-auto !py-1.5" value={changeStatus} onChange={(e) => setChangeStatus(e.target.value)}>
              <option value="pending">待复核</option>
              <option value="">全部</option>
              <option value="confirmed">已确认</option>
              <option value="dismissed">已忽略</option>
            </select>
          </div>
          {!changes.length ? (
            <div className="ht-muted text-center py-6">这个筛选下没有变更。定时任务每天 04:30 检查最多 5 个到期来源。</div>
          ) : (
            <div className="space-y-3 max-h-[65vh] overflow-auto ht-scroll">
              {changes.map((c) => (
                <article key={c.id} className="ht-card !shadow-none p-3">
                  <div className="flex items-center gap-2 mb-1.5">
                    <span className={`ht-severity ht-severity-${c.severity || 'low'}`}>{severityLabel(c.severity)}</span>
                    <span className={`ht-status ${c.status === 'confirmed' ? 'ht-status-reviewed' : c.status === 'dismissed' ? 'ht-status-pending' : 'ht-status-pending'}`}>
                      {changeStatusLabel(c.status)}
                    </span>
                    <span className="ml-auto text-[11px] text-muted-foreground">{c.createdAt}</span>
                  </div>
                  <a className="ht-link text-[13px] block" href={c.sourceUrl} target="_blank" rel="noreferrer">
                    {c.sourcePublisher} · {c.sourceTitle || c.sourceUrl}
                  </a>
                  {c.summary && <p className="ht-muted mt-1">{c.summary}</p>}
                  <div className="flex flex-wrap items-center gap-1.5 mt-2">
                    {affectedKeys(c).slice(0, 4).map((k) => (
                      <Link key={k} to={'/entry/' + k} className="ht-tag ht-link !bg-primary/10 !text-primary">
                        {k}
                      </Link>
                    ))}
                    {affectedKeys(c).length > 4 && (
                      <span className="ht-muted">+{affectedKeys(c).length - 4} 条</span>
                    )}
                  </div>
                  {c.status === 'pending' ? (
                    <div className="flex gap-2 mt-2.5">
                      <button className="ht-btn ht-btn-primary !py-1.5" onClick={() => review(c, 'confirmed')}>
                        确认
                      </button>
                      <button className="ht-btn ht-btn-ghost !py-1.5" onClick={() => review(c, 'dismissed')}>
                        忽略
                      </button>
                      <button className="ht-btn ht-btn-ghost !py-1.5 ml-auto" onClick={() => toggleDiff(c)}>
                        {diffOpen === c.id ? '收起差异' : '逐字差异'}
                      </button>
                    </div>
                  ) : (
                    <div className="flex items-center gap-2 mt-2">
                      {c.reviewedAt && <p className="ht-muted">复核于 {c.reviewedAt}</p>}
                      <button className="ht-btn ht-btn-ghost !py-1 !px-2 ml-auto" onClick={() => toggleDiff(c)}>
                        {diffOpen === c.id ? '收起差异' : '逐字差异'}
                      </button>
                    </div>
                  )}

                  {diffOpen === c.id && (
                    <div className="mt-2 border-t border-border/40 pt-2">
                      {diffErr && <div className="text-[12px] text-red-600 mb-1.5">{diffErr}</div>}
                      {diffLoading && !diffs[c.id] ? (
                        <div className="ht-muted">正在计算逐字差异…</div>
                      ) : (
                        <DiffView resp={diffs[c.id]} />
                      )}
                    </div>
                  )}
                </article>
              ))}
            </div>
          )}
        </section>
      </div>

      <details className="mt-5 text-[13px]">
        <summary className="cursor-pointer ht-muted">远程部署时填写雷达令牌</summary>
        <input
          className="ht-input mt-2"
          value={radarToken}
          placeholder="X-Radar-Token（本机访问可留空）"
          onChange={(e) => setRadarToken(e.target.value)}
          onBlur={saveToken}
        />
      </details>
    </div>
  )
}

function DiffView({ resp }: { resp?: DiffResp }) {
  if (!resp) {
    return <div className="ht-muted">尚未加载差异。</div>
  }
  if (!resp.available) {
    return <div className="ht-muted">{resp.reason || '没有可对比的正文'}</div>
  }
  const s = resp.stats
  return (
    <div className="flex flex-col gap-2">
      <div className="flex flex-wrap items-center gap-2 text-[11px]">
        <span className="text-emerald-700 dark:text-emerald-400">新增 {s?.added ?? 0} 字</span>
        <span className="text-red-600 dark:text-red-400">删除 {s?.removed ?? 0} 字</span>
        <span className="text-muted-foreground/70">未变 {s?.unchanged ?? 0} 字</span>
        {!!s?.modified && <span className="text-muted-foreground/70">改 {s.modified} 处</span>}
        {resp.oldFetchedAt && (
          <span className="ml-auto text-muted-foreground/60">
            {resp.oldFetchedAt} → {resp.newFetchedAt}
          </span>
        )}
      </div>
      {resp.note && <div className="text-[11px] text-amber-700 dark:text-amber-400">{resp.note}</div>}
      {resp.truncated && (
        <div className="text-[11px] text-amber-700 dark:text-amber-400">差异过长，已截断显示</div>
      )}
      <div className="flex max-h-[320px] flex-col gap-1 overflow-y-auto text-[12px] leading-relaxed">
        {(resp.blocks || []).map((b, i) => (
          <div key={i} className="whitespace-pre-wrap break-words">
            {b.type === 'equal' && <span className="text-muted-foreground/60">{b.text}</span>}
            {b.type === 'del' && (
              <span className="rounded bg-red-50 px-1 text-red-700 dark:bg-red-500/15 dark:text-red-300">
                {b.text}
              </span>
            )}
            {b.type === 'add' && (
              <span className="rounded bg-emerald-50 px-1 text-emerald-700 dark:bg-emerald-500/15 dark:text-emerald-300">
                {b.text}
              </span>
            )}
            {b.type === 'mod' &&
              b.segments.map((sg, si) => (
                <span
                  key={si}
                  className={
                    sg.t === 'del'
                      ? 'bg-red-100 text-red-700 line-through decoration-red-400/60 dark:bg-red-500/20 dark:text-red-300'
                      : sg.t === 'add'
                        ? 'bg-emerald-100 text-emerald-800 dark:bg-emerald-500/20 dark:text-emerald-300'
                        : 'text-muted-foreground/60'
                  }
                >
                  {sg.v}
                </span>
              ))}
          </div>
        ))}
        {!resp.blocks?.length && <div className="ht-muted">正文没有差异。</div>}
      </div>
    </div>
  )
}

function Stat({ v, k }: { v: number; k: string }) {
  return (
    <div className="ht-card p-4 text-center">
      <strong className="block text-2xl font-semibold">{v}</strong>
      <span className="ht-muted">{k}</span>
    </div>
  )
}
