import { useEffect, useState } from 'react'
import { RefreshCw, Sparkles } from 'lucide-react'
import { api, postApi } from '../api'
import { cn } from '../lib/utils'
import BaguaAnim from '../components/BaguaAnim'

/**
 * 算卦页（/divination）
 *
 * 对接后端 POST /api/htlb/mini/chat（htlb-knowledge 薄代理 → 本地 Python 算卦智能体 mini_agent）。
 * 分工与项目一贯的边界一致：**排盘走确定性计算**（tianzhi-core 八字引擎 + 奇门九宫），
 * **断语走本地全文检索**（C/E/F/G 等模块语料，逐条带出处）；模型只负责把两者串成人话，不能改写盘面。
 *
 * 提供出生信息后，后端会一并返回命盘摘要（chart）；奇门问题按起局时间排盘并检索 E 模块。
 */

type Citation = {
  rank?: number
  title?: string
  source?: string
  sourceUrl?: string
  grade?: string
}

type Chart = {
  input?: { birth?: string; gender?: string; longitude?: number; true_solar?: boolean }
  pillars?: { year?: string; month?: string; day?: string; hour?: string }
  dayMaster?: string
  strength?: string
  pattern?: string
  yongshen?: Record<string, unknown>
  current?: { year?: number; yearGanzhi?: string; dayunGanzhi?: string }
}

type MiniChatResp = {
  content?: string
  model?: string
  chart?: Chart
  citations?: Citation[]
  tools?: string[]
  elapsedMs?: number
}

type Status = { available?: boolean; status?: string; detail?: string; model?: string }

const GENDERS = [
  { label: '男', value: 'male' },
  { label: '女', value: 'female' },
]

const PRESETS = ['今年整体运势如何', '事业与财运算一卦', '感情姻缘怎么看', '该不该换工作', '这次投资能不能做']

/** 命盘里的喜用/忌神字段可能是字符串也可能是数组，统一拍平显示 */
function joinWuxing(v: unknown): string {
  if (v == null) return ''
  const arr = Array.isArray(v) ? v : [v]
  const chars = arr
    .flatMap((x) => (Array.isArray(x) ? x : [x]))
    .map((x) => String(x))
    .join('')
    .split('')
    .filter((c) => '木火土金水'.includes(c))
  return Array.from(new Set(chars)).join(' ')
}

export default function Divination() {
  const [birth, setBirth] = useState('')
  const [gender, setGender] = useState('male')
  const [city, setCity] = useState('')
  const [longitude, setLongitude] = useState('')
  const [qimenTime, setQimenTime] = useState('')
  const [question, setQuestion] = useState('')
  const [loading, setLoading] = useState(false)
  const [resp, setResp] = useState<MiniChatResp | null>(null)
  const [err, setErr] = useState('')
  const [status, setStatus] = useState<Status | null>(null)

  // 进入页面探测本地算卦智能体是否就绪
  useEffect(() => {
    let alive = true
    api('/api/htlb/mini/status')
      .then((s) => alive && setStatus((s as Status) || null))
      .catch(() => alive && setStatus(null))
    return () => {
      alive = false
    }
  }, [])

  const online = !!status?.available && status?.status === 'ready'

  const ask = async (q?: string) => {
    const message = (q ?? question).trim()
    if (!message && !birth) {
      setErr('先报出生时间，或直接写个卦题')
      return
    }
    if (q) setQuestion(q)
    setLoading(true)
    setErr('')
    try {
      const lng = longitude.trim() ? Number(longitude) : undefined
      const data = (await postApi('/api/htlb/mini/chat', {
        message: message || '请先看命盘，再给我今年的整体运势解读。',
        roleId: 'qimen',
        roleName: '奇门师傅',
        profile: {
          birth: birth || undefined,
          gender,
          city: city.trim() || undefined,
          longitude: lng != null && Number.isFinite(lng) ? lng : undefined,
          qimenTime: qimenTime ? qimenTime.replace('T', ' ') : undefined,
        },
      })) as MiniChatResp | null
      if (!data || !data.content) {
        setResp(null)
        setErr('智能体未返回内容，请换个问法再试')
        return
      }
      setResp(data)
    } catch (e) {
      setResp(null)
      setErr((e as Error).message)
    } finally {
      setLoading(false)
    }
  }

  return (
    <div className="mx-auto max-w-3xl px-4 py-6 sm:px-5 md:px-8 md:py-8">
      <section className="mb-6">
        <div className="flex flex-wrap items-center gap-2">
          <h1 className="text-2xl font-semibold tracking-tight">算卦</h1>
          <span
            className={cn(
              'flex items-center gap-1 rounded-full px-2 py-0.5 text-[10px]',
              online
                ? 'bg-emerald-100 text-emerald-700 dark:bg-emerald-500/20 dark:text-emerald-300'
                : 'bg-black/5 text-muted-foreground dark:bg-white/10',
            )}
            title={status?.detail || (online ? '本地模型就绪' : '后端智能体未就绪')}
          >
            <span className={cn('h-1.5 w-1.5 rounded-full', online ? 'bg-emerald-500' : 'bg-zinc-400')} />
            {online ? '在线' : '未就绪'}
          </span>
          {status?.model && <span className="text-[10px] text-muted-foreground/60">{status.model}</span>}
        </div>
        <p className="ht-muted mt-1.5">
          八字与奇门排盘走确定性计算，断语走本地全文检索并逐条带出处 ·
          排盘只认出生/起局时间，模型不能改写盘面
        </p>
      </section>

      <BaguaAnim />

      <div className="ht-card mb-5 p-4">
        <div className="flex flex-wrap items-end gap-3">
          <label className="flex flex-col gap-1">
            <span className="text-[11px] text-muted-foreground">出生时间（公历）</span>
            <input
              type="datetime-local"
              className="ht-input !w-auto"
              value={birth}
              onChange={(e) => setBirth(e.target.value)}
            />
          </label>
          <label className="flex flex-col gap-1">
            <span className="text-[11px] text-muted-foreground">性别</span>
            <select
              className="ht-input !w-auto !py-2"
              value={gender}
              onChange={(e) => setGender(e.target.value)}
            >
              {GENDERS.map((g) => (
                <option key={g.value} value={g.value}>
                  {g.label}
                </option>
              ))}
            </select>
          </label>
          <label className="flex flex-col gap-1">
            <span className="text-[11px] text-muted-foreground">出生城市（真太阳时）</span>
            <input
              className="ht-input !w-auto"
              placeholder="如 北京，可留空"
              value={city}
              onChange={(e) => setCity(e.target.value)}
            />
          </label>
          <label className="flex flex-col gap-1">
            <span className="text-[11px] text-muted-foreground">经度（可填则优先生效）</span>
            <input
              className="ht-input !w-28"
              placeholder="116.4"
              value={longitude}
              onChange={(e) => setLongitude(e.target.value)}
            />
          </label>
          <label className="flex flex-col gap-1">
            <span className="text-[11px] text-muted-foreground">奇门起局时间（留空用现在）</span>
            <input
              type="datetime-local"
              className="ht-input !w-auto"
              value={qimenTime}
              onChange={(e) => setQimenTime(e.target.value)}
            />
          </label>
        </div>

        <div className="mt-4 flex flex-col gap-2">
          <span className="text-[11px] text-muted-foreground">卦题</span>
          <textarea
            className="ht-input min-h-[76px] resize-y"
            maxLength={2000}
            placeholder="问什么？例如：今年适合换工作吗 / 这笔钱投出去划不划算"
            value={question}
            onChange={(e) => setQuestion(e.target.value)}
          />
          <div className="flex flex-wrap gap-1.5">
            {PRESETS.map((p) => (
              <button
                key={p}
                onClick={() => ask(p)}
                disabled={loading}
                className="rounded-full border border-border/60 px-2.5 py-1 text-[11px] text-muted-foreground transition-colors hover:border-primary/40 hover:text-foreground disabled:opacity-50"
              >
                {p}
              </button>
            ))}
          </div>
        </div>

        <button className="ht-btn ht-btn-primary mt-4" onClick={() => ask()} disabled={loading}>
          {loading ? <RefreshCw size={14} className="animate-spin" /> : <Sparkles size={14} />}
          {loading ? '起卦中…' : '起卦解盘'}
        </button>
      </div>

      {err && (
        <div className="mb-4 rounded-lg border border-red-200 bg-red-50 px-3 py-2 text-[13px] text-red-700 dark:border-red-500/30 dark:bg-red-500/10 dark:text-red-300">
          <div>{err}</div>
          {/无法连接|未启动|503|未就绪|模型/.test(err) && (
            <div className="mt-1 text-[12px] text-red-600/80 dark:text-red-300/70">
              提示：算卦依赖本地智能体，请在 E:\Projects\HTLB-Platform 下启动
              <code className="mx-1 rounded bg-black/5 px-1 dark:bg-white/10">python tools/mini_server.py</code>
            </div>
          )}
        </div>
      )}

      {resp && (
        <div className="flex flex-col gap-5">
          {resp.chart && <ChartView chart={resp.chart} />}

          <section className="ht-card p-5">
            <h2 className="mb-2 text-[14px] font-medium">解读</h2>
            <MarkdownLite text={resp.content ?? ''} />
            {resp.tools && resp.tools.length > 0 && (
              <div className="mt-3 flex flex-wrap gap-1">
                {resp.tools.map((t) => (
                  <span key={t} className="ht-tag">
                    {t}
                  </span>
                ))}
              </div>
            )}
            {resp.citations && resp.citations.length > 0 && (
              <div className="mt-3 flex flex-col gap-1 border-t border-border/40 pt-2">
                {resp.citations.map((c, i) => (
                  <div key={i} className="text-[11px] text-muted-foreground">
                    <span className="text-primary">[{c.rank ?? i + 1}]</span> {c.title}
                    {c.source ? ` · ${c.source}` : ''}
                    {c.grade ? ` · ${c.grade}` : ''}
                    {c.sourceUrl && (
                      <a
                        href={c.sourceUrl}
                        target="_blank"
                        rel="noreferrer"
                        className="ml-1 underline decoration-dotted underline-offset-2 hover:text-foreground"
                      >
                        出处
                      </a>
                    )}
                  </div>
                ))}
              </div>
            )}
            <div className="mt-2 text-[10px] text-muted-foreground/60">
              {resp.model}
              {resp.elapsedMs ? ` · ${resp.elapsedMs}ms` : ''}
            </div>
          </section>

          <p className="ht-muted text-[11px] leading-relaxed">
            命盘/奇门盘为程序计算结果（tianzhi-core + lunar-python），断语来自可回查的语料库；
            模型只做串联，不改写盘面。本内容仅供娱乐与自我反思，不构成任何投资、医疗或法律建议。
          </p>
        </div>
      )}
    </div>
  )
}

function ChartView({ chart }: { chart: Chart }) {
  const p = chart.pillars || {}
  const cur = chart.current || {}
  const ys = chart.yongshen || {}
  const lucky = [joinWuxing(ys.yong), joinWuxing(ys.xi)].filter(Boolean).join(' / ')
  const unlucky = [joinWuxing(ys.ji), joinWuxing(ys.chou)].filter(Boolean).join(' / ')

  return (
    <section className="ht-card p-4">
      <div className="mb-3 flex items-center justify-between">
        <h2 className="text-[14px] font-medium">命盘（程序计算）</h2>
        <span className="text-[10px] text-muted-foreground">
          {chart.input?.birth}
          {chart.input?.gender ? ` · ${chart.input.gender}` : ''}
          {chart.input?.true_solar ? ` · 真太阳时（经度 ${chart.input.longitude}）` : ''}
        </span>
      </div>
      <div className="grid grid-cols-2 gap-3 md:grid-cols-4">
        <Kv label="年柱" value={p.year || '—'} />
        <Kv label="月柱" value={p.month || '—'} />
        <Kv label="日柱" value={p.day || '—'} />
        <Kv label="时柱" value={p.hour || '—'} />
        <Kv label="日主" value={chart.dayMaster || '—'} strong />
        <Kv label="日主强弱" value={chart.strength || '—'} />
        <Kv label="格局" value={chart.pattern || '—'} />
        <Kv label="当前大运" value={cur.dayunGanzhi || '—'} />
        <Kv label="今年流年" value={cur.yearGanzhi ? `${cur.yearGanzhi}（${cur.year}）` : '—'} />
        <Kv label="喜用五行" value={lucky || '—'} />
        <Kv label="忌神五行" value={unlucky || '—'} />
      </div>
    </section>
  )
}

function Kv({ label, value, strong }: { label: string; value: string; strong?: boolean }) {
  return (
    <div className="ht-kv">
      <span>{label}</span>
      <strong className={cn(!strong && '!text-[13px] !font-medium')}>{value}</strong>
    </div>
  )
}

/**
 * 轻量 Markdown 渲染：模型输出的 **加粗**、- 列表、# 标题按排版显示，避免星号直接露出来。
 * 只覆盖模型常见输出，不做完整 Markdown 解析。
 */
function renderInline(text: string, keyPrefix: string) {
  return text.split(/\*\*(.+?)\*\*/g).map((seg, i) =>
    i % 2 === 1 ? (
      <strong key={`${keyPrefix}b${i}`} className="font-semibold text-foreground">
        {seg}
      </strong>
    ) : (
      <span key={`${keyPrefix}t${i}`}>{seg}</span>
    ),
  )
}

function MarkdownLite({ text }: { text: string }) {
  const blocks: Array<{ type: 'h' | 'p' | 'ul'; lines: string[] }> = []
  for (const raw of text.replace(/\r/g, '').split('\n')) {
    const line = raw.trim()
    if (!line) continue
    if (/^[-—*_·]{3,}$/.test(line)) continue // 分隔线
    const last = blocks[blocks.length - 1]
    const wholeBold = line.match(/^\*\*(.+?)[：:]?\*\*[：:]?$/) // 整行加粗当小标题：**运势解析：**
    const hash = line.match(/^#{1,4}\s+(.*)$/)
    const li = line.match(/^[-*]\s+(.*)$/)
    if (wholeBold || hash) {
      blocks.push({ type: 'h', lines: [(wholeBold ? wholeBold[1] : hash![1]).replace(/[：:]$/, '')] })
    } else if (li) {
      if (last?.type === 'ul') last.lines.push(li[1])
      else blocks.push({ type: 'ul', lines: [li[1]] })
    } else {
      blocks.push({ type: 'p', lines: [line] })
    }
  }
  return (
    <div className="ht-brush flex flex-col gap-1.5 text-[15px] leading-[1.9] tracking-wide text-foreground/90">
      {blocks.map((b, i) =>
        b.type === 'h' ? (
          <div key={i} className="mt-3 flex items-center gap-2 first:mt-0">
            <span className="h-3.5 w-0.5 shrink-0 rounded bg-primary/70" />
            <span className="text-[17px] font-medium">{renderInline(b.lines[0], `h${i}`)}</span>
          </div>
        ) : b.type === 'ul' ? (
          <ul key={i} className="flex flex-col gap-1 pl-1">
            {b.lines.map((l, j) => (
              <li key={j} className="flex gap-2">
                <span className="mt-[9px] h-1 w-1 shrink-0 rounded-full bg-primary/50" />
                <span>{renderInline(l, `${i}-${j}`)}</span>
              </li>
            ))}
          </ul>
        ) : (
          <p key={i}>{renderInline(b.lines[0], `p${i}`)}</p>
        ),
      )}
    </div>
  )
}
