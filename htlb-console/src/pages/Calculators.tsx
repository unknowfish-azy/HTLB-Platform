import { useEffect, useMemo, useState } from 'react'
import { Link } from 'react-router-dom'
import { api, postApi } from '../api'

type Rule = { ruleKey: string; name: string; formula?: string }
type CalcResult = {
  ruleKey: string
  result: Record<string, unknown>
  trace?: string[]
  sourceUrl?: string
  sourceTitle?: string
  disclaimer?: string
}

const LABELS: Record<string, string> = {
  label: '口径',
  rawYears: '折算年限（未封顶）',
  usedYears: '计发年限',
  monthlyWage: '月工资',
  baseWage: '计发基数',
  capApplied: '是否触发 3 倍封顶',
  capBaseWage: '3 倍封顶基数',
  severance: '经济补偿',
  noticePay: '代通知金',
  total: '合计',
  grade: '伤残等级',
  months: '计发月数',
  amount: '补助金',
  deposit: '押金',
  unpaidRent: '欠租',
  damages: '损坏赔偿',
  contractPenalty: '合同违约金',
  actualLoss: '实际损失',
  maxReferencePenalty: '违约金参考上限',
  adjustedPenalty: '调整后违约金',
  penaltyReduced: '违约金是否酌减',
  rawRefund: '直接计算可退',
  refund: '估算可退',
}

function money(v: unknown) {
  if (v === null || v === undefined || v === '') return '—'
  return Number(v).toLocaleString('zh-CN', { maximumFractionDigits: 2 })
}

function formatResult(key: string, value: unknown) {
  if (value === null || value === undefined) return '—'
  if (typeof value === 'boolean') return value ? '是' : '否'
  if (key === 'label') return String(value)
  if (key === 'penaltyReduced') return value ? '是' : '否'
  if (typeof value === 'number') return money(value)
  return String(value)
}

export default function Calculators() {
  const [rules, setRules] = useState<Rule[]>([])
  const [active, setActive] = useState('severance_cn')
  const [loading, setLoading] = useState(false)
  const [result, setResult] = useState<CalcResult | null>(null)
  const [err, setErr] = useState('')

  const [forms, setForms] = useState({
    severance: { monthlyWage: 10000, years: 3, months: 0, localAvgWage: null as number | null, noticePay: false },
    injury: { monthlyWage: 8000, grade: 9 },
    rent: { deposit: 5000, unpaidRent: 0, damages: 0, contractPenalty: 0, actualLoss: null as number | null },
  })

  const activeRule = useMemo(() => rules.find((r) => r.ruleKey === active), [rules, active])

  const heroLabel = useMemo(() => {
    if (!result) return ''
    return result.ruleKey === 'severance_cn'
      ? '补偿合计（N / N+1）'
      : result.ruleKey === 'work_injury_cn'
        ? '一次性伤残补助金'
        : '估算可退押金'
  }, [result])

  const heroValue = useMemo(() => {
    if (!result) return null
    const r = result.result
    return result.ruleKey === 'severance_cn'
      ? (r.total as number)
      : result.ruleKey === 'work_injury_cn'
        ? (r.amount as number)
        : (r.refund as number)
  }, [result])

  const loadRules = async () => {
    try {
      const r = (await api('/api/htlb/calc/rules')) || []
      setRules(r)
      if (r.length && !r.some((x: Rule) => x.ruleKey === active)) setActive(r[0].ruleKey)
    } catch (x) {
      console.warn('算账规则加载失败', x)
    }
  }

  useEffect(() => {
    loadRules()
  }, [])

  const switchRule = (key: string) => {
    setActive(key)
    setResult(null)
    setErr('')
  }

  const calculate = async () => {
    setErr('')
    setLoading(true)
    setResult(null)
    try {
      const input = { ...forms[active === 'severance_cn' ? 'severance' : active === 'work_injury_cn' ? 'injury' : 'rent'] }
      Object.keys(input).forEach((k) => {
        const v = (input as Record<string, unknown>)[k]
        if (v === '' || v === undefined) delete (input as Record<string, unknown>)[k]
      })
      setResult((await postApi('/api/htlb/calc/' + active, input)) as CalcResult)
    } catch (x) {
      setErr('计算失败：' + (x as Error).message)
    } finally {
      setLoading(false)
    }
  }

  return (
    <div className="max-w-5xl mx-auto px-5 md:px-8 py-8">
      <div className="flex flex-wrap items-start justify-between gap-3 mb-6 sm:gap-4">
        <div>
          <h1 className="text-xl font-semibold tracking-tight">算账</h1>
          <p className="ht-muted mt-1">把法条里的“月数/倍数/上限”拆成可复核的算式。每个结果都带公式、参数来源和免责声明。</p>
        </div>
        <Link to="/decisions" className="ht-btn ht-btn-ghost shrink-0">
          记一条决策 →
        </Link>
      </div>

      <div className="flex flex-wrap gap-1.5 mb-5">
        {rules.length ? (
          rules.map((r) => (
            <button
              key={r.ruleKey}
              className={`ht-btn !py-1.5 ${active === r.ruleKey ? 'ht-btn-primary' : 'ht-btn-ghost'}`}
              onClick={() => switchRule(r.ruleKey)}
            >
              {r.name}
            </button>
          ))
        ) : (
          <span className="ht-btn ht-btn-ghost !py-1.5">算账规则</span>
        )}
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-5">
        <section className="ht-card p-5">
          <h2 className="text-[15px] font-semibold mb-1">{activeRule ? activeRule.name : '输入'}</h2>
          {activeRule?.formula && <p className="ht-muted mb-4">{activeRule.formula}</p>}

          {active === 'severance_cn' && (
            <form
              className="space-y-3"
              onSubmit={(e) => {
                e.preventDefault()
                calculate()
              }}
            >
              <div className="grid grid-cols-2 gap-3">
                <NumF label="月工资（元）" value={forms.severance.monthlyWage} onChange={(v) => setF('severance', 'monthlyWage', v)} />
                <NumF
                  label="当地上年度职工月平均工资（元，可空）"
                  value={forms.severance.localAvgWage}
                  onChange={(v) => setF('severance', 'localAvgWage', v)}
                />
              </div>
              <div className="grid grid-cols-2 gap-3">
                <NumF label="工作年限 · 整年" value={forms.severance.years} onChange={(v) => setF('severance', 'years', v)} />
                <NumF label="零头 · 月（0-11）" value={forms.severance.months} onChange={(v) => setF('severance', 'months', v)} />
              </div>
              <label className="flex items-center gap-2 text-[13px] cursor-pointer">
                <input
                  type="checkbox"
                  checked={forms.severance.noticePay}
                  onChange={(e) => setForms((f) => ({ ...f, severance: { ...f.severance, noticePay: e.target.checked } }))}
                />
                未提前 30 日书面通知，另算 1 个月代通知金（N+1）
              </label>
              <button className="ht-btn ht-btn-primary" type="submit" disabled={loading}>
                {loading ? '计算中…' : '计算经济补偿'}
              </button>
            </form>
          )}

          {active === 'work_injury_cn' && (
            <form
              className="space-y-3"
              onSubmit={(e) => {
                e.preventDefault()
                calculate()
              }}
            >
              <Label text="伤残等级">
                <select
                  className="ht-input"
                  value={forms.injury.grade}
                  onChange={(e) => setForms((f) => ({ ...f, injury: { ...f.injury, grade: Number(e.target.value) } }))}
                >
                  {Array.from({ length: 10 }, (_, i) => (
                    <option key={i + 1} value={i + 1}>
                      {i + 1} 级
                    </option>
                  ))}
                </select>
              </Label>
              <NumF label="本人工资（元）" value={forms.injury.monthlyWage} onChange={(v) => setF('injury', 'monthlyWage', v)} />
              <p className="ht-muted">本人工资通常指受伤前 12 个月平均月缴费工资，上下限按当地规定。</p>
              <button className="ht-btn ht-btn-primary" type="submit" disabled={loading}>
                {loading ? '计算中…' : '计算一次性伤残补助金'}
              </button>
            </form>
          )}

          {active === 'rent_deposit_cn' && (
            <form
              className="space-y-3"
              onSubmit={(e) => {
                e.preventDefault()
                calculate()
              }}
            >
              <div className="grid grid-cols-2 gap-3">
                <NumF label="押金（元）" value={forms.rent.deposit} onChange={(v) => setF('rent', 'deposit', v)} />
                <NumF
                  label="实际损失（元，可空）"
                  value={forms.rent.actualLoss}
                  onChange={(v) => setF('rent', 'actualLoss', v)}
                />
              </div>
              <div className="grid grid-cols-2 gap-3">
                <NumF label="欠租（元）" value={forms.rent.unpaidRent} onChange={(v) => setF('rent', 'unpaidRent', v)} />
                <NumF label="损坏赔偿（元）" value={forms.rent.damages} onChange={(v) => setF('rent', 'damages', v)} />
              </div>
              <NumF label="合同约定违约金（元）" value={forms.rent.contractPenalty} onChange={(v) => setF('rent', 'contractPenalty', v)} />
              <button className="ht-btn ht-btn-primary" type="submit" disabled={loading}>
                {loading ? '计算中…' : '估算可退押金'}
              </button>
            </form>
          )}

          {err && <div className="text-[13px] text-red-600 mt-3">{err}</div>}
        </section>

        <section className="ht-card p-5">
          <h2 className="text-[15px] font-semibold mb-4">结果</h2>
          {!result ? (
            <div className="ht-muted text-center py-10">填完左边，点计算。结果会同时给出算式和来源，方便你复核。</div>
          ) : (
            <div>
              <div className="rounded-xl bg-primary/5 border border-primary/20 p-4 mb-4">
                <div className="text-[12px] text-muted-foreground">{heroLabel}</div>
                <div className="text-2xl font-semibold text-primary mt-1">¥ {money(heroValue)}</div>
                <div className="ht-muted mt-1">
                  {result.ruleKey === 'severance_cn'
                    ? `口径：${(result.result.label as string) ?? ''}`
                    : result.ruleKey === 'rent_deposit_cn'
                      ? result.result.penaltyReduced
                        ? '违约金按参考上限酌减后'
                        : '按合同直接计算'
                      : ''}
                </div>
              </div>

              <div className="grid grid-cols-2 gap-2.5">
                {Object.entries(result.result).map(([k, v]) => (
                  <div key={k} className="ht-kv">
                    <span>{LABELS[k] || k}</span>
                    <strong>{formatResult(k, v)}</strong>
                  </div>
                ))}
              </div>

              <h3 className="text-[13px] font-semibold mt-5 mb-2">算式 trace</h3>
              <ol className="ht-trace list-decimal list-inside">
                {(result.trace || []).map((t, i) => (
                  <li key={i}>{t}</li>
                ))}
              </ol>

              <div className="ht-card !shadow-none p-3 mt-4">
                <div className="flex items-center justify-between text-[12px] mb-1">
                  <span className="font-medium">来源</span>
                  <span className="ht-verify ht-verify-reachable">规则参数</span>
                </div>
                <a className="ht-link text-[13px] break-all" href={result.sourceUrl} target="_blank" rel="noreferrer">
                  {result.sourceTitle || result.sourceUrl}
                </a>
                <p className="ht-muted mt-1.5">{result.disclaimer}</p>
              </div>
            </div>
          )}
        </section>
      </div>
    </div>
  )

  function setF(group: 'severance' | 'injury' | 'rent', key: string, v: number | null) {
    setForms((f) => ({ ...f, [group]: { ...f[group], [key]: v } }))
  }
}

function NumF({ label, value, onChange }: { label: string; value: number | null; onChange: (v: number | null) => void }) {
  return (
    <Label text={label}>
      <input
        className="ht-input"
        type="number"
        min={0}
        step="0.01"
        value={value ?? ''}
        onChange={(e) => onChange(e.target.value === '' ? null : Number(e.target.value))}
      />
    </Label>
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
