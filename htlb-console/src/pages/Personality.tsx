import { useState } from 'react'
import { Brain, ChevronLeft, RefreshCw } from 'lucide-react'
import { cn } from '../lib/utils'
import sbtiRaw from '../data/sbti.json'

/**
 * SBTI 赛博人格测试页（/personality）
 *
 * 题库与人格库来自 datasets/normalized/B_sbti.json（上游 pingfanfan/SBTI，MIT），
 * 已随仓库落地并复制到 src/data/sbti.json 随前端打包。
 * 评分走**确定性算法**（维度求和 → L/M/H → 曼哈顿距离 → 相似度），不调用大模型，
 * 与上游 engine_js 的 calcDimensionScores / scoresToLevels / matchType / determineResult 逐条对齐。
 */

type Option = { label: string; value: number }

type Question = {
  id: string
  dim?: string
  text: string
  options: Option[]
  special?: boolean
  kind?: string
}

type SbtiType = { code: string; pattern?: string; cn: string; intro: string; desc: string }

type SbtiData = {
  name: string
  upstream: { repo: string; origin: string; license: string }
  stats: {
    questions_main: number
    questions_special: number
    dimensions: number
    types_standard: number
    types_special: number
  }
  dimension_order: string[]
  dimensions: Record<string, { name: string; model: string; levels: Record<string, string> }>
  types_standard: SbtiType[]
  types_special: SbtiType[]
  questions: { main: Question[]; special: Question[] }
  config: {
    scoring: {
      levelThresholds: { L: number[]; M: number[]; H: number[] }
      maxDistance: number
      fallbackThreshold: number
    }
    display: {
      title: string
      subtitle: string
      author: string
      funNote: string
      funNoteSpecial: string
    }
    drinkGate: { questionId: string; triggerValue: number; drunkTriggerValue: number }
  }
}

const SBTI = sbtiRaw as unknown as SbtiData
const LEVEL_NUM: Record<string, number> = { L: 1, M: 2, H: 3 }
const LEVEL_LABEL: Record<string, string> = { L: '低', M: '中', H: '高' }

type Ranked = SbtiType & { distance: number; exact: number; similarity: number }

type Result = {
  primary: Ranked
  secondary: Ranked | null
  rankings: Ranked[]
  mode: 'normal' | 'drunk' | 'fallback'
  levels: Record<string, string>
}

/** 等级 → 数值后逐维求曼哈顿距离，similarity = round((1 - distance/maxDistance) * 100) */
function matchType(levels: Record<string, string>, pattern: string) {
  const target = pattern.replace(/-/g, '').split('')
  let distance = 0
  let exact = 0
  SBTI.dimension_order.forEach((dim, i) => {
    const u = LEVEL_NUM[levels[dim]] || 2
    const t = LEVEL_NUM[target[i]] || 2
    const diff = Math.abs(u - t)
    distance += diff
    if (diff === 0) exact++
  })
  const max = SBTI.config.scoring.maxDistance || 30
  const similarity = Math.max(0, Math.round((1 - distance / max) * 100))
  return { distance, exact, similarity }
}

function evaluate(answers: Record<string, number>, queue: Question[]): Result {
  // 1) 同维度两题分值求和（每题 1/2/3，范围 2-6）
  const scores: Record<string, number> = {}
  queue.forEach((q) => {
    if (!q.dim) return
    const v = answers[q.id]
    if (v == null) return
    scores[q.dim] = (scores[q.dim] || 0) + v
  })

  // 2) 原始分 → L/M/H 等级
  const th = SBTI.config.scoring.levelThresholds
  const levels: Record<string, string> = {}
  Object.entries(scores).forEach(([dim, score]) => {
    levels[dim] = score <= th.L[1] ? 'L' : score >= th.H[0] ? 'H' : 'M'
  })

  // 3) 与 25 个标准人格逐维比对并排序
  const rankings: Ranked[] = SBTI.types_standard
    .map((t) => ({ ...t, ...matchType(levels, t.pattern || '') }))
    .sort((a, b) => a.distance - b.distance || b.exact - a.exact || b.similarity - a.similarity)

  const best = rankings[0]
  const gate = SBTI.config.drinkGate
  const isDrunk = answers['drink_gate_q2'] === gate.drunkTriggerValue
  const drunk = SBTI.types_special.find((t) => t.code === 'DRUNK')
  const hhhh = SBTI.types_special.find((t) => t.code === 'HHHH')

  // 4) 特殊覆盖：酒鬼命中 → DRUNK；匹配率过低 → HHHH 兜底
  if (isDrunk && drunk) {
    return {
      primary: { ...drunk, ...matchType(levels, drunk.pattern || '') },
      secondary: best,
      rankings,
      mode: 'drunk',
      levels,
    }
  }
  if (best.similarity < SBTI.config.scoring.fallbackThreshold && hhhh) {
    return {
      primary: { ...hhhh, ...matchType(levels, hhhh.pattern || '') },
      secondary: best,
      rankings,
      mode: 'fallback',
      levels,
    }
  }
  return { primary: best, secondary: rankings[1] || null, rankings, mode: 'normal', levels }
}

/** 把「爱好」特殊题随机插进 30 题中间（上游行为：Always shown at random position） */
function buildQueue(): Question[] {
  const gate = SBTI.questions.special.find((q) => q.kind === 'drink_gate')
  const queue = [...SBTI.questions.main]
  if (gate) queue.splice(Math.floor(Math.random() * (queue.length + 1)), 0, gate)
  return queue
}

export default function Personality() {
  const [phase, setPhase] = useState<'intro' | 'quiz' | 'result'>('intro')
  const [queue, setQueue] = useState<Question[]>([])
  const [step, setStep] = useState(0)
  const [answers, setAnswers] = useState<Record<string, number>>({})
  const [result, setResult] = useState<Result | null>(null)

  const gate = SBTI.questions.special.find((q) => q.kind === 'drink_gate')
  const gateChild = SBTI.questions.special.find((q) => q.kind === 'drink_trigger')

  const start = () => {
    setAnswers({})
    setResult(null)
    setStep(0)
    setQueue(buildQueue())
    setPhase('quiz')
  }

  const answer = (q: Question, value: number) => {
    const nextAnswers = { ...answers, [q.id]: value }
    let nextQueue = queue
    // 命中「饮酒」时，把追问插到当前题之后（上游：drink_gate_q2 is inserted after）
    if (gate && gateChild && q.kind === 'drink_gate' && value === SBTI.config.drinkGate.triggerValue) {
      if (!queue.some((x) => x.id === gateChild.id)) {
        nextQueue = [...queue]
        nextQueue.splice(step + 1, 0, gateChild)
      }
    }
    const nextStep = step + 1
    setAnswers(nextAnswers)
    setQueue(nextQueue)
    setStep(nextStep)
    if (nextStep >= nextQueue.length) {
      setResult(evaluate(nextAnswers, nextQueue))
      setPhase('result')
    }
  }

  const back = () => {
    if (step === 0) return
    const prev = queue[step - 1]
    const next = { ...answers }
    delete next[prev.id]
    const nextQueue =
      gate && gateChild && prev.kind === 'drink_gate' && queue[step]?.id === gateChild.id
        ? queue.filter((x) => x.id !== gateChild.id)
        : queue
    setAnswers(next)
    setQueue(nextQueue)
    setStep(step - 1)
  }

  const current = queue[step]
  const answered = Object.keys(answers).filter((k) => k.startsWith('q')).length

  return (
    <div className="mx-auto max-w-3xl px-5 py-8 md:px-8">
      <section className="mb-6">
        <h1 className="text-2xl font-semibold tracking-tight">人格测试</h1>
        <p className="ht-muted mt-1.5">
          {SBTI.config.display.subtitle} · {SBTI.stats.questions_main + SBTI.stats.questions_special} 题 ·{' '}
          {SBTI.stats.dimensions} 维度 · {SBTI.stats.types_standard + SBTI.stats.types_special} 人格（含隐藏款）
        </p>
      </section>

      {phase === 'intro' && (
        <div className="ht-card p-6">
          <div className="mb-4 flex h-12 w-12 items-center justify-center rounded-2xl bg-primary/10 text-primary">
            <Brain size={22} strokeWidth={1.6} />
          </div>
          <h2 className="text-[15px] font-semibold">{SBTI.config.display.title}</h2>
          <p className="ht-muted mt-2">{SBTI.config.display.funNote}</p>
          <ul className="ht-muted mt-4 flex flex-col gap-1.5 text-[12px]">
            <li>· 30 道主问题，每题 3 档，覆盖 S/E/A/Ac/So 五模型 15 维度</li>
            <li>· 另有 1 道随机位置的特殊题，可能触发隐藏人格</li>
            <li>· 评分是确定性算法：维度求和 → 低/中/高 → 与 25 个人格逐维比对取最近</li>
            <li>· 题目与人格库来自 {SBTI.upstream.repo}（{SBTI.upstream.license}），{SBTI.config.display.author}</li>
          </ul>
          <button className="ht-btn ht-btn-primary mt-6" onClick={start}>
            <Brain size={15} strokeWidth={1.8} />
            开始测试
          </button>
        </div>
      )}

      {phase === 'quiz' && current && (
        <div className="ht-card p-6">
          <div className="mb-4 flex items-center justify-between text-[11px] text-muted-foreground">
            <span>
              第 {step + 1} / {queue.length} 题
            </span>
            <span>{answered} 题已答</span>
          </div>
          <div className="mb-5 h-1 w-full overflow-hidden rounded-full bg-black/5 dark:bg-white/10">
            <div
              className="h-full rounded-full bg-primary transition-all duration-300"
              style={{ width: `${Math.round((step / queue.length) * 100)}%` }}
            />
          </div>

          <p className="mb-5 text-[15px] font-medium leading-relaxed">{current.text}</p>

          <div className="flex flex-col gap-2">
            {current.options.map((o) => (
              <button
                key={o.value}
                onClick={() => answer(current, o.value)}
                className={cn(
                  'rounded-lg border px-3.5 py-2.5 text-left text-[13px] transition-colors',
                  answers[current.id] === o.value
                    ? 'border-primary/50 bg-primary/10'
                    : 'border-border/60 hover:border-primary/40 hover:bg-black/[0.03] dark:hover:bg-white/[0.04]',
                )}
              >
                {o.label}
              </button>
            ))}
          </div>

          <div className="mt-5 flex items-center justify-between">
            <button className="ht-btn ht-btn-ghost" onClick={back} disabled={step === 0}>
              <ChevronLeft size={14} />
              上一题
            </button>
            <button className="ht-btn ht-btn-ghost" onClick={start} title="重新开始">
              <RefreshCw size={14} />
              重新开始
            </button>
          </div>
        </div>
      )}

      {phase === 'result' && result && (
        <ResultView
          result={result}
          onRetest={() => {
            start()
          }}
        />
      )}
    </div>
  )
}

function ResultView({ result, onRetest }: { result: Result; onRetest: () => void }) {
  const { primary, secondary, mode, levels, rankings } = result
  const others = rankings.filter((r) => r.code !== primary.code).slice(0, 5)

  return (
    <div className="flex flex-col gap-5">
      <section className="ht-card p-6">
        <div className="flex flex-wrap items-baseline gap-2">
          <span className="text-[26px] font-semibold tracking-tight">{primary.cn}</span>
          <span className="rounded bg-primary/10 px-1.5 py-0.5 font-mono text-[12px] text-primary">
            {primary.code}
          </span>
          {mode === 'drunk' && <span className="ht-tag ht-tag-cost">隐藏人格 · 酒鬼</span>}
          {mode === 'fallback' && <span className="ht-tag ht-tag-cost">隐藏人格 · 兜底</span>}
        </div>
        <p className="mt-2 text-[14px] font-medium">{primary.intro}</p>
        <p className="ht-muted mt-1">
          匹配率 {primary.similarity}% · 精准命中 {primary.exact}/{SBTI.dimension_order.length} 个维度
          {secondary ? ` · 次选 ${secondary.cn}（${secondary.code}）` : ''}
        </p>
        <p className="mt-4 whitespace-pre-wrap text-[13px] leading-relaxed">{primary.desc}</p>
        <div className="mt-4 border-t border-border/40 pt-3 text-[11px] text-muted-foreground">
          {(mode === 'normal' ? SBTI.config.display.funNote : SBTI.config.display.funNoteSpecial) +
            ` 题目与人格库：${SBTI.upstream.repo}（${SBTI.upstream.license}）`}
        </div>
        <button className="ht-btn ht-btn-primary mt-5" onClick={onRetest}>
          <RefreshCw size={14} />
          再测一次
        </button>
      </section>

      <section className="ht-card p-4">
        <h2 className="mb-3 text-[14px] font-medium">十五维度</h2>
        <div className="grid grid-cols-1 gap-2 sm:grid-cols-2 lg:grid-cols-3">
          {SBTI.dimension_order.map((dim) => {
            const d = SBTI.dimensions[dim]
            const lv = levels[dim] || 'M'
            return (
              <div key={dim} className="ht-kv">
                <span className="flex items-center gap-1.5">
                  {d?.name || dim} · {d?.model || ''}
                  <em
                    className={cn(
                      'not-italic rounded px-1 text-[10px]',
                      lv === 'H'
                        ? 'bg-emerald-100 text-emerald-700 dark:bg-emerald-500/20 dark:text-emerald-300'
                        : lv === 'L'
                          ? 'bg-amber-100 text-amber-700 dark:bg-amber-500/20 dark:text-amber-300'
                          : 'bg-black/5 text-muted-foreground dark:bg-white/10',
                    )}
                  >
                    {lv}·{LEVEL_LABEL[lv]}
                  </em>
                </span>
                <strong className="!text-[12px] !font-normal !leading-relaxed">
                  {d?.levels?.[lv] || '—'}
                </strong>
              </div>
            )
          })}
        </div>
      </section>

      <section className="ht-card p-4">
        <h2 className="mb-2 text-[14px] font-medium">相近人格</h2>
        <div className="flex flex-col gap-1">
          {others.map((o) => (
            <div
              key={o.code}
              className="flex items-center justify-between border-b border-border/40 py-1.5 text-[13px] last:border-0"
            >
              <span>
                {o.cn} <span className="font-mono text-[11px] text-muted-foreground">{o.code}</span>
              </span>
              <span className="text-[12px] text-muted-foreground">
                距离 {o.distance} · 匹配率 {o.similarity}%
              </span>
            </div>
          ))}
        </div>
      </section>
    </div>
  )
}
