import { useEffect, useState } from 'react'
import { Compass, RefreshCw } from 'lucide-react'
import { api } from '../api'
import { cn } from '../lib/utils'

/**
 * 奇门遁甲排盘页
 *
 * 数据来源：后端 GET /api/htlb/qimen/pan（htlb-knowledge 薄代理 → 本地 Python qimen_server）。
 * 排盘是**确定性算法**（时柱 + 节气 → 遁局 → 九宫盘面），算法来源 qfdk/qimen（MIT），
 * 已与上游实跑逐盘比对一致（690 项 / 10 盘零差异，见 tools/_qimen_verify.log）。
 * 本页不调用任何大模型：算的归算，检索归检索，杜绝「回忆阴遁几局」式幻觉。
 */

type SiZhu = { year: string; month: string; day: string; time: string }

type Gong = {
  gong: string
  gong_name: string
  di_gan: string
  tian_gan: string
  xing: string
  men: string
  shen: string
}

type Pan = {
  method: string
  when: string
  lunar_date: string
  si_zhu: SiZhu
  jie_qi: string
  fu_tou_zhi: string
  yuan: string
  yin_yang: string
  ju_num: number
  ju_full: string
  xun: string
  xun_shou: string
  kong_wang: string[]
  kong_wang_gong: string[]
  ma_zhi: string
  ma_gong: string
  zhi_fu_gong: string
  zhi_fu_luo_gong: string
  zhi_fu_xing: string
  zhi_fu_gong_landing: string
  zhi_shi_gong: string
  zhi_shi_gong_raw: string
  zhi_shi_men: string
  di_pan: Record<string, string>
  tian_pan: Record<string, string>
  jiu_xing: Record<string, string>
  ba_men: Record<string, string>
  ba_shen: Record<string, string>
  an_gan: Record<string, string>
  gongs: Gong[]
}

const METHODS = ['时家', '日家', '月家', '年家'] as const

/** Date -> "YYYY-MM-DDTHH:mm"（datetime-local 控件要求的本地时间格式） */
function toLocalInput(d: Date): string {
  const p = (n: number) => String(n).padStart(2, '0')
  return `${d.getFullYear()}-${p(d.getMonth() + 1)}-${p(d.getDate())}T${p(d.getHours())}:${p(d.getMinutes())}`
}

export default function Qimen() {
  const [when, setWhen] = useState(() => toLocalInput(new Date()))
  const [method, setMethod] = useState<string>('时家')
  const [pan, setPan] = useState<Pan | null>(null)
  const [loading, setLoading] = useState(false)
  const [err, setErr] = useState('')

  const load = async (w: string, m: string) => {
    if (!w) {
      setErr('请选择排盘时间')
      return
    }
    setLoading(true)
    setErr('')
    try {
      const data = (await api('/api/htlb/qimen/pan', { when: w, method: m })) as Pan | null
      if (!data || !data.gongs) {
        setPan(null)
        setErr('排盘失败：服务未返回盘面数据')
        return
      }
      setPan(data)
    } catch (e) {
      setPan(null)
      setErr((e as Error).message)
    } finally {
      setLoading(false)
    }
  }

  // 挂载即排当前时刻的一盘
  useEffect(() => {
    load(toLocalInput(new Date()), '时家')
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [])

  const now = () => {
    const w = toLocalInput(new Date())
    setWhen(w)
    load(w, method)
  }

  return (
    <div className="max-w-4xl mx-auto px-5 md:px-8 py-8">
      <section className="mb-6">
        <h1 className="text-2xl font-semibold tracking-tight">奇门遁甲排盘</h1>
        <p className="ht-muted mt-1.5">
          确定性排盘 · 算法源自 qfdk/qimen（MIT）· 与上游逐盘比对一致（690 项 / 10 盘零差异）·
          本页不调用大模型，杜绝「回忆遁局」式幻觉
        </p>
      </section>

      <div className="ht-card p-4 mb-5">
        <div className="flex flex-wrap items-end gap-2">
          <label className="flex flex-col gap-1">
            <span className="text-[11px] text-muted-foreground">排盘时间（公历）</span>
            <input
              type="datetime-local"
              className="ht-input !w-auto"
              value={when}
              onChange={(e) => setWhen(e.target.value)}
              onKeyDown={(e) => e.key === 'Enter' && load(when, method)}
            />
          </label>
          <label className="flex flex-col gap-1">
            <span className="text-[11px] text-muted-foreground">排盘方法</span>
            <select
              className="ht-input !w-auto !py-2"
              value={method}
              onChange={(e) => setMethod(e.target.value)}
            >
              {METHODS.map((m) => (
                <option key={m} value={m}>
                  {m}
                </option>
              ))}
            </select>
          </label>
          <button className="ht-btn ht-btn-primary" onClick={() => load(when, method)} disabled={loading}>
            {loading ? <RefreshCw size={14} className="animate-spin" /> : <Compass size={14} />}
            排一盘
          </button>
          <button className="ht-btn ht-btn-ghost" onClick={now} disabled={loading}>
            此刻
          </button>
        </div>
      </div>

      {err && (
        <div className="mb-4 rounded-lg border border-red-200 bg-red-50 px-3 py-2 text-[13px] text-red-700 dark:border-red-500/30 dark:bg-red-500/10 dark:text-red-300">
          <div>{err}</div>
          {/无法连接|未启动|503/.test(err) && (
            <div className="mt-1 text-[12px] text-red-600/80 dark:text-red-300/70">
              提示：请在 E:\Projects\HTLB-Platform 下启动本地排盘服务
              <code className="mx-1 rounded bg-black/5 px-1 dark:bg-white/10">python tools/qimen_server.py</code>
            </div>
          )}
        </div>
      )}

      {pan && <PanView pan={pan} />}
    </div>
  )
}

function PanView({ pan }: { pan: Pan }) {
  const kong = new Set(pan.kong_wang_gong || [])
  const s = pan.si_zhu

  return (
    <div className="flex flex-col gap-5">
      {/* 盘面概要 */}
      <section className="ht-card p-4">
        <div className="grid grid-cols-2 md:grid-cols-4 gap-3">
          <Kv label="公历" value={pan.when} />
          <Kv label="农历" value={pan.lunar_date} />
          <Kv label="四柱" value={`${s.year} ${s.month} ${s.day} ${s.time}`} />
          <Kv label="节气" value={`${pan.jie_qi} · ${pan.yuan}`} />
          <Kv label="遁局" value={pan.ju_full} strong />
          <Kv label="旬首" value={`${pan.xun}（${pan.xun_shou}）`} />
          <Kv label="旬空" value={pan.kong_wang.length ? pan.kong_wang.join(' ') : '无'} />
          <Kv label="驿马" value={pan.ma_zhi || '无'} />
          <Kv
            label="值符"
            value={`${pan.zhi_fu_xing}（原${pan.zhi_fu_gong}宫 → 落${pan.zhi_fu_luo_gong || pan.zhi_fu_gong}宫）`}
          />
          <Kv label="值使" value={`${pan.zhi_shi_men}（落${pan.zhi_shi_gong}宫）`} />
          <Kv label="排盘方法" value={pan.method} />
          <Kv label="阴阳遁" value={pan.yin_yang} />
        </div>
      </section>

      {/* 九宫盘（洛书方位：巽离坤 / 震中兑 / 艮坎乾） */}
      <section className="ht-card p-4">
        <div className="flex items-center justify-between mb-3">
          <h2 className="text-[14px] font-medium">九宫盘</h2>
          <div className="flex flex-wrap items-center gap-2 text-[10px] text-muted-foreground">
            <Legend className="bg-primary/15 border-primary/40" text="值符宫" />
            <Legend className="bg-amber-100 border-amber-400/60 dark:bg-amber-500/20" text="值使宫" />
            <Legend className="bg-zinc-200/70 border-zinc-400/60 dark:bg-zinc-500/20" text="空亡宫" />
            <Legend className="bg-emerald-100 border-emerald-400/60 dark:bg-emerald-500/20" text="驿马宫" />
          </div>
        </div>

        <div className="grid grid-cols-3 gap-2">
          {pan.gongs.map((g) => {
            const isZhiFu = g.gong === (pan.zhi_fu_gong_landing || pan.zhi_fu_gong)
            const isZhiShi = g.gong === pan.zhi_shi_gong
            const isKong = kong.has(g.gong)
            const isMa = !!pan.ma_gong && g.gong === pan.ma_gong
            return (
              <div
                key={g.gong}
                className={cn(
                  'relative min-h-[112px] rounded-lg border p-2 flex flex-col gap-1',
                  isZhiFu ? 'border-primary/40 bg-primary/[0.06]' : 'border-border/60 bg-black/[0.02] dark:bg-white/[0.02]',
                  isZhiShi && !isZhiFu && 'border-amber-400/60 bg-amber-500/[0.06]',
                  isKong && !isZhiFu && !isZhiShi && 'border-zinc-400/50 bg-zinc-500/[0.06]',
                )}
              >
                <div className="flex items-center justify-between">
                  <span className="text-[10px] text-muted-foreground">
                    {g.gong_name}·{g.gong}宫
                  </span>
                  <span className="flex items-center gap-1">
                    {isMa && <span className="ht-tag ht-tag-cost">驿马</span>}
                    {isKong && <span className="ht-tag">空</span>}
                    {g.shen && <span className="text-[11px] font-medium">{g.shen}</span>}
                  </span>
                </div>

                {(g.xing || g.men) && (
                  <div className="flex flex-wrap items-center gap-1.5">
                    {g.xing && <span className="text-[12px] font-medium text-primary">{g.xing}</span>}
                    {g.men && <span className="text-[12px] font-medium">{g.men}</span>}
                  </div>
                )}

                <div className="flex items-center gap-1.5 mt-auto">
                  <span className="text-[10px] text-muted-foreground">天</span>
                  <span className="text-[15px] font-semibold leading-none">{g.tian_gan || '—'}</span>
                  <span className="text-[10px] text-muted-foreground">地</span>
                  <span className="text-[15px] font-semibold leading-none text-foreground/80">{g.di_gan || '—'}</span>
                </div>

                <div className="text-[10px] text-muted-foreground/70">暗干 {pan.an_gan?.[g.gong] || '—'}</div>

                {(isZhiFu || isZhiShi) && (
                  <span className="absolute right-1.5 bottom-1.5 flex gap-1">
                    {isZhiFu && <span className="ht-tag ht-tag-cost">值符</span>}
                    {isZhiShi && <span className="ht-tag">值使</span>}
                  </span>
                )}
              </div>
            )
          })}
        </div>

        <p className="ht-muted mt-3 text-[11px]">
          每宫自上而下：八神 · 九星 · 八门 · 天盘干 / 地盘干 · 暗干。九星「禽芮」为天禽寄坤二宫（天芮与天禽同宫）。
        </p>
      </section>

      <p className="ht-muted text-[11px] leading-relaxed">
        本盘为确定性排盘结果，算法来源 qfdk/qimen（MIT），已与上游实跑逐盘比对一致；
        盘面自校验（八门 / 八神 / 九星各 8 位唯一、天地盘三奇六仪完整）未通过时后端会直接拒绝出盘。
        排盘仅供参考，不构成任何决策建议。
      </p>
    </div>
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

function Legend({ className, text }: { className: string; text: string }) {
  return (
    <span className="inline-flex items-center gap-1">
      <span className={cn('inline-block w-3 h-3 rounded border', className)} />
      {text}
    </span>
  )
}
