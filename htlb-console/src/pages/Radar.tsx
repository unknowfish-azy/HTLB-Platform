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
      await Promise.all([loadSources(), loadChanges(), loadPendingCount()])
    } catch (x) {
      setErr('加载失败：' + (x as Error).message)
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

      <div className="grid grid-cols-2 md:grid-cols-4 gap-3 mb-5">
        <Stat v={sources.length} k="雷达来源" />
        <Stat v={pendingTotal} k="待复核变更" />
        <Stat v={reachableCount} k="来源可达" />
        <Stat v={brokenCount} k="抓取失败" />
      </div>

      {checkMsg && <div className="ht-card !shadow-none p-3 mb-3 text-[13px]">{checkMsg}</div>}
      {err && <div className="text-[13px] text-red-600 mb-3">{err}</div>}

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-5">
        <section className="ht-card p-5">
          <div className="flex items-center justify-between mb-3">
            <h2 className="text-[15px] font-semibold">来源</h2>
            <span className="ht-muted">每域名最多 2 个，避免单一站点刷屏</span>
          </div>
          <div className="overflow-x-auto">
            <table className="w-full text-[13px]">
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

        <section className="ht-card p-5">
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
            <div className="space-y-3">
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
                    </div>
                  ) : (
                    c.reviewedAt && <p className="ht-muted mt-2">复核于 {c.reviewedAt}</p>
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

function Stat({ v, k }: { v: number; k: string }) {
  return (
    <div className="ht-card p-4 text-center">
      <strong className="block text-2xl font-semibold">{v}</strong>
      <span className="ht-muted">{k}</span>
    </div>
  )
}
