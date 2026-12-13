import { useEffect, useState } from 'react'
import { Shapes, RefreshCw, AlertTriangle, Loader2 } from 'lucide-react'
import { api, statusApi } from '../api'

/**
 * 五行人格页（/wuxing）
 *
 * 数据来源：后端 GET /api/htlb/wuxing/persona（htlb-knowledge 薄代理 → 本地 Python wuxing_server）。
 * 推导链：出生 → 四柱 → 日主 → 五行强弱 → 喜用神 → 十四主星。
 *
 * 这是**确定性推导**：同一组输入必得同一结果，全程不调用大模型（"算的归算"）。
 * 排盘来自 tianzhi-core（MIT），主星来自 nihaixia（MulanPSL-2.0 声明）——接口返回里带了
 * source 字段，页面照实展示，这是 CC/Mulan 类协议对署名的基本要求。
 *
 * ⚠ 结果属传统术数文化参照，非客观心理测评，界面底部固定展示 caveat 免责语。
 */

type SiZhu = { year: string; month: string; day: string; hour: string }

type Star = { name: string; wuxing: string; feature: string }

type Persona = {
  input?: { birth?: string; gender?: string; longitude?: number; true_solar?: boolean }
  si_zhu?: SiZhu
  day_master?: string
  day_master_wuxing?: string
  strength_label?: string
  yongshen?: { yong?: string; xi?: string; ji?: string; method?: string }
  wuxing_count?: Record<string, number>
  missing_wuxing?: string[]
  matched_stars?: Star[]
  sheng?: string
  ke?: string
  image?: string
  hint?: string
  source?: { paipan?: string; stars?: string }
  caveat?: string
}

const WUXING_ORDER = ['木', '火', '土', '金', '水'] as const

/** 五行对应色：明暗两套，避免暗色主题下固定色对比度不足 */
const WUXING_COLOR: Record<string, string> = {
  木: 'text-green-700 dark:text-green-400',
  火: 'text-red-700 dark:text-red-400',
  土: 'text-amber-800 dark:text-amber-500',
  金: 'text-yellow-700 dark:text-yellow-400',
  水: 'text-blue-700 dark:text-blue-400',
}

/** Date -> "YYYY-MM-DDTHH:mm"（datetime-local 要求的本地时间格式） */
function toLocalInput(d: Date): string {
  const p = (n: number) => String(n).padStart(2, '0')
  return `${d.getFullYear()}-${p(d.getMonth() + 1)}-${p(d.getDate())}T${p(d.getHours())}:${p(d.getMinutes())}`
}

const DEFAULT_CAVEAT = '五行人格为传统术数的文化参照，非客观心理测评，不可作诊断依据。'

export default function Wuxing() {
  const [birth, setBirth] = useState(() => toLocalInput(new Date()))
  const [gender, setGender] = useState('male')
  const [city, setCity] = useState('')
  const [p, setP] = useState<Persona | null>(null)
  const [loading, setLoading] = useState(false)
  const [err, setErr] = useState('')
  const [online, setOnline] = useState<boolean | null>(null)

  const run = async (overrideDate?: Date) => {
    const b = overrideDate ? toLocalInput(overrideDate) : birth
    setLoading(true)
    setErr('')
    try {
      // 后端薄代理透传 Python 响应 {ok, persona:{si_zhu,...}}，si_zhu 在 persona 层
      const payload = (await api('/api/htlb/wuxing/persona', {
        birth: b,
        gender,
        city: city || undefined,
      })) as { ok?: boolean; persona?: Persona } | Persona | null
      const data = (
        payload && typeof payload === 'object' && 'persona' in payload && payload.persona
          ? payload.persona
          : payload
      ) as Persona | null
      if (!data || !data.si_zhu) {
        setP(null)
        setErr('推导失败：服务未返回命盘数据')
        return
      }
      setP(data)
    } catch (e) {
      setP(null)
      setErr((e as Error).message || '推导失败')
    } finally {
      setLoading(false)
    }
  }

  // 挂载先探服务是否在线，在线则起算当前时刻
  useEffect(() => {
    statusApi('/api/htlb/wuxing/status')
      .then((s) => {
        const ok = s === 'online'
        setOnline(ok)
        if (ok) run(new Date())
      })
      .catch(() => setOnline(false))
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [])

  const pillars = p?.si_zhu ? `${p.si_zhu.year} ${p.si_zhu.month} ${p.si_zhu.day} ${p.si_zhu.hour}` : ''

  return (
    <div className="max-w-4xl mx-auto px-4 py-6 sm:px-5 md:px-8 md:py-8">
      <section className="mb-6 flex items-start justify-between gap-4">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight">五行人格</h1>
          <p className="ht-muted mt-1.5">
            出生 → 四柱 → 日主 → 五行 → 十四主星 · 确定性推导，同输入必得同结果 · 本页不调用大模型
          </p>
        </div>
        {online !== null && (
          <span
            className={`shrink-0 mt-1 text-[11px] px-2 py-1 rounded-full border ${
              online
                ? 'border-primary/25 text-primary bg-primary/10'
                : 'border-border text-muted-foreground bg-black/5 dark:bg-white/5'
            }`}
          >
            {online ? '服务在线' : '服务离线'}
          </span>
        )}
      </section>

      <div className="ht-card p-4 mb-5">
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
              className="ht-input !w-auto"
              value={gender}
              onChange={(e) => setGender(e.target.value)}
            >
              <option value="male">男</option>
              <option value="female">女</option>
            </select>
          </label>

          <label className="flex flex-col gap-1">
            <span className="text-[11px] text-muted-foreground">城市（可选，用于真太阳时）</span>
            <input
              className="ht-input !w-auto"
              placeholder="如：北京"
              value={city}
              onChange={(e) => setCity(e.target.value)}
            />
          </label>

          <button
            className="ht-btn ht-btn-primary flex items-center gap-1.5"
            disabled={loading}
            onClick={() => run()}
          >
            {loading ? <Loader2 className="w-4 h-4 animate-spin" /> : <Shapes className="w-4 h-4" />}
            {loading ? '推导中…' : '推导'}
          </button>

          <button
            className="ht-btn ht-btn-ghost border border-border flex items-center gap-1.5"
            disabled={loading}
            onClick={() => {
              setBirth(toLocalInput(new Date()))
              run(new Date())
            }}
          >
            <RefreshCw className="w-4 h-4" />
            用此刻
          </button>
        </div>

        {online === false && (
          <p className="mt-3 text-[12px] text-amber-700 dark:text-amber-500">
            本地五行服务未运行，无法推导。需先启动：<code>python tools/wuxing_server.py</code>
          </p>
        )}
        {err && <p className="mt-3 text-[13px] text-destructive">{err}</p>}
      </div>

      {p && (
        <>
          <div className="grid gap-5 md:grid-cols-2">
            <section className="ht-card p-5">
              <h2 className="text-sm font-medium mb-3">命盘与五行</h2>
              <dl className="grid grid-cols-[76px_1fr] gap-y-2.5 gap-x-3 text-[13px]">
                <dt className="text-muted-foreground">四柱</dt>
                <dd className="font-mono tracking-wider">{pillars}</dd>

                <dt className="text-muted-foreground">日主</dt>
                <dd>
                  <span className="font-medium">{p.day_master}</span>
                  <span className={WUXING_COLOR[p.day_master_wuxing ?? '']}>
                    　五行属 {p.day_master_wuxing}
                  </span>
                </dd>

                <dt className="text-muted-foreground">强弱</dt>
                <dd>{p.strength_label}</dd>

                <dt className="text-muted-foreground">五行分布</dt>
                <dd className="flex flex-wrap gap-x-3 gap-y-1">
                  {WUXING_ORDER.map((w) => (
                    <span key={w} className={WUXING_COLOR[w]}>
                      {w} {p.wuxing_count?.[w] ?? 0}
                    </span>
                  ))}
                </dd>

                {!!p.missing_wuxing?.length && (
                  <>
                    <dt className="text-muted-foreground">缺行</dt>
                    <dd>
                      {p.missing_wuxing.join('、')}
                      <span className="text-muted-foreground">（文化意象，非事实）</span>
                    </dd>
                  </>
                )}

                <dt className="text-muted-foreground">生克</dt>
                <dd>
                  {p.day_master_wuxing} 生 {p.sheng}；{p.day_master_wuxing} 克 {p.ke}
                </dd>

                <dt className="text-muted-foreground">喜用神</dt>
                <dd>
                  用 <span className={WUXING_COLOR[p.yongshen?.yong ?? '']}>{p.yongshen?.yong}</span>
                  　喜 <span className={WUXING_COLOR[p.yongshen?.xi ?? '']}>{p.yongshen?.xi}</span>
                  　忌 <span className={WUXING_COLOR[p.yongshen?.ji ?? '']}>{p.yongshen?.ji}</span>
                  {p.yongshen?.method && (
                    <span className="text-muted-foreground">　{p.yongshen.method}</span>
                  )}
                </dd>
              </dl>
            </section>

            <section className="ht-card p-5">
              <h2 className="text-sm font-medium mb-3">
                对应主星
                <span className="text-muted-foreground font-normal">　{ p.matched_stars?.length ?? 0 } 颗 · 五行属 {p.day_master_wuxing}</span>
              </h2>
              <div className="flex flex-col gap-2">
                {(p.matched_stars ?? []).map((s) => (
                  <div
                    key={s.name}
                    className="border border-border/50 rounded-lg px-3 py-2 flex items-start justify-between gap-3"
                  >
                    <div>
                      <div className="text-[14px] font-medium">{s.name}</div>
                      <div className="text-[12px] text-muted-foreground mt-0.5">{s.feature}</div>
                    </div>
                    <span className={`shrink-0 text-[11px] ${WUXING_COLOR[s.wuxing] ?? ''}`}>
                      {s.wuxing}
                    </span>
                  </div>
                ))}
                {!p.matched_stars?.length && (
                  <p className="text-[13px] text-muted-foreground">未匹配到主星</p>
                )}
              </div>

              <h2 className="text-sm font-medium mt-5 mb-2">意象与建议</h2>
              <p className="text-[13px] leading-relaxed">{p.image}</p>
              <p className="text-[13px] leading-relaxed text-muted-foreground mt-1">{p.hint}</p>
            </section>
          </div>

          <p className="ht-muted mt-5 flex items-start gap-1.5 text-[12px]">
            <AlertTriangle className="w-3.5 h-3.5 mt-0.5 shrink-0" />
            <span>
              {p.caveat || DEFAULT_CAVEAT}
              {p.source && (
                <span className="block mt-0.5">
                  排盘 {p.source.paipan} · 主星 {p.source.stars}
                </span>
              )}
            </span>
          </p>
        </>
      )}
    </div>
  )
}
