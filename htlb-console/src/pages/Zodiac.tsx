import { useState } from 'react'
import { Star } from 'lucide-react'
import { cn } from '../lib/utils'
import ZodiacAnim from '../components/ZodiacAnim'

/**
 * 星座页（/zodiac）
 *
 * 纯本地确定性推算：出生月日 → 黄道十二宫之一，再读取本地整理的星座卡内容。
 * 不做任何大模型调用，也不与「证据条目」体系混用——星座属娱乐内容，
 * 页面里明确标注了它不构成决策依据。
 */

type Sign = {
  name: string
  en: string
  start: [number, number]
  end: [number, number]
  element: '火象' | '土象' | '风象' | '水象'
  ruler: string
  keywords: string[]
  reading: string
  tip: string
}

const SIGNS: Sign[] = [
  {
    name: '白羊座',
    en: 'Aries',
    start: [3, 21],
    end: [4, 19],
    element: '火象',
    ruler: '火星',
    keywords: ['先冲再说', '直给', '耐不住'],
    reading:
      '起手速度是十二星座里最快的，看到机会先动手，方案边跑边改。好处是不内耗、不拖延；代价是常常在别人还没讲完时就下了结论。',
    tip: '把「三分钟热度」用在对的事上：挑一件需要立刻启动的事，让它吃到你这股劲。',
  },
  {
    name: '金牛座',
    en: 'Taurus',
    start: [4, 20],
    end: [5, 20],
    element: '土象',
    ruler: '金星',
    keywords: ['求稳', '会算账', '抗造'],
    reading:
      '对「值不值」的敏感度高，钱和时间都花在自己确认过的地方。慢热但黏性强，一旦认准就很难被别人的焦虑推着走。',
    tip: '适合做长期现金流类决策：预算、定投、房租谈判——把耐力兑现成数字。',
  },
  {
    name: '双子座',
    en: 'Gemini',
    start: [5, 21],
    end: [6, 21],
    element: '风象',
    ruler: '水星',
    keywords: ['话多', '换挡快', '信息瘾'],
    reading:
      '同时开很多线程，靠信息获得安全感，学东西快、丢东西也快。优势是任何话题都能接上，风险是每件事都停在了解阶段。',
    tip: '每季度只挑一个话题深挖一层，把「知道」变成「能讲清楚」。',
  },
  {
    name: '巨蟹座',
    en: 'Cancer',
    start: [6, 22],
    end: [7, 22],
    element: '水象',
    ruler: '月亮',
    keywords: ['护巢', '感受细', '记性好'],
    reading:
      '对安全感和「自己人」的边界特别在意，情绪雷达比多数人敏锐，记着别人忘掉的细节。攻击性通常不出手，出多是为了护住身边的人。',
    tip: '把情绪当数据用：先写下触发点，再决定要不要回应。',
  },
  {
    name: '狮子座',
    en: 'Leo',
    start: [7, 23],
    end: [8, 22],
    element: '火象',
    ruler: '太阳',
    keywords: ['要体面', '扛现场', '给面子'],
    reading:
      '天然适合站在台前，被认可时产出的质量会明显上升。在意体面，也因此不太愿意在人前示弱；对朋友大方是真的。',
    tip: '把「要面子」换成「要结果」：谈钱时先摆事实，少较劲。',
  },
  {
    name: '处女座',
    en: 'Virgo',
    start: [8, 23],
    end: [9, 22],
    element: '土象',
    ruler: '水星',
    keywords: ['抠细节', '清单控', '改到能用'],
    reading:
      '习惯先把流程拆开看，找出哪一步会坏，再把风险点一个个消掉。对模糊的说法耐受度低，容易被当作挑剔，其实是怕返工。',
    tip: '给自己定「够好就行」的完成标准，避免把 90 分磨成 95 分。',
  },
  {
    name: '天秤座',
    en: 'Libra',
    start: [9, 23],
    end: [10, 23],
    element: '风象',
    ruler: '金星',
    keywords: ['求平衡', '怕冲突', '选择困难'],
    reading:
      '擅长站在双方视角看问题，因此常常最难看的是自己那一票。关系里追求不撕破脸，代价是拖到局面自己变坏。',
    tip: '给选择设个截止时间，到点按已有信息决定，不再补一轮比较。',
  },
  {
    name: '天蝎座',
    en: 'Scorpio',
    start: [10, 24],
    end: [11, 22],
    element: '水象',
    ruler: '冥王星',
    keywords: ['深潜', '记得清', '全或无'],
    reading:
      '对事情的兴趣通常从「表面怎样」迅速滑向「背后为什么」，一旦投入就是全部投入。信任门槛高，破了之后很难复原。',
    tip: '把注意力投在可复盘的领域：查资料、拆规则、做尽调——你会做得比别人细。',
  },
  {
    name: '射手座',
    en: 'Sagittarius',
    start: [11, 23],
    end: [12, 21],
    element: '火象',
    ruler: '木星',
    keywords: ['看远方', '要自由', '说走就走'],
    reading:
      '先看到三年后，再回到眼前；对束缚的耐受度低，宁愿换环境也不愿长期憋着。乐观是资源，但也容易低估执行细节。',
    tip: '给每个大方向配一个 30 天可验证的小动作，别让愿景停留在情绪里。',
  },
  {
    name: '摩羯座',
    en: 'Capricorn',
    start: [12, 22],
    end: [1, 19],
    element: '土象',
    ruler: '土星',
    keywords: ['长跑', '扛事', '延迟满足'],
    reading:
      '把时间当筹码，愿意用当下的不舒服换后面的确定性。责任感强，常年在替别人兜底，也因此容易硬扛到透支。',
    tip: '定期结算自己的体力与情绪余额，别把「能扛」当成默认设置。',
  },
  {
    name: '水瓶座',
    en: 'Aquarius',
    start: [1, 20],
    end: [2, 18],
    element: '风象',
    ruler: '天王星',
    keywords: ['抽离', '新玩法', '不服默认'],
    reading:
      '对「向来如此」的说法会本能地反问一句为什么，喜欢从系统层面看问题。跟人保持一段舒服的距离，不是冷淡，是需要空间。',
    tip: '把反常规的想法落成一个可跑的小实验，比争论更有说服力。',
  },
  {
    name: '双鱼座',
    en: 'Pisces',
    start: [2, 19],
    end: [3, 20],
    element: '水象',
    ruler: '海王星',
    keywords: ['共情', '做梦', '心软'],
    reading:
      '能快速接收到别人的情绪，也因此容易替别人承担。想象力丰富，靠感觉判断的准确度有时高于分析。',
    tip: '先分清「我的事」和「别人的事」，再决定要不要伸手——善意也要有边界。',
  },
]

function signOf(month: number, day: number): Sign {
  const v = month * 100 + day
  return (
    SIGNS.find((s) => {
      const a = s.start[0] * 100 + s.start[1]
      const b = s.end[0] * 100 + s.end[1]
      // 摩羯座跨年：12/22 - 1/19
      return a <= b ? v >= a && v <= b : v >= a || v <= b
    }) || SIGNS[0]
  )
}

const ELEMENT_STYLE: Record<Sign['element'], string> = {
  火象: 'bg-red-50 text-red-600 dark:bg-red-500/15 dark:text-red-300',
  土象: 'bg-amber-50 text-amber-700 dark:bg-amber-500/15 dark:text-amber-300',
  风象: 'bg-sky-50 text-sky-600 dark:bg-sky-500/15 dark:text-sky-300',
  水象: 'bg-indigo-50 text-indigo-600 dark:bg-indigo-500/15 dark:text-indigo-300',
}

const pad = (n: number) => String(n).padStart(2, '0')

export default function Zodiac() {
  const [birthday, setBirthday] = useState('')
  const [picked, setPicked] = useState<Sign | null>(null)

  const fromBirthday = birthday ? signOf(Number(birthday.slice(5, 7)), Number(birthday.slice(8, 10))) : null
  const shown = fromBirthday || picked

  return (
    <div className="mx-auto max-w-3xl px-5 py-8 md:px-8">
      <section className="mb-6">
        <h1 className="text-2xl font-semibold tracking-tight">星座</h1>
        <p className="ht-muted mt-1.5">
          按出生月日推算黄道十二宫 · 本地确定性对照表，不调用大模型 · 娱乐内容，不构成决策依据
        </p>
      </section>

      {/* 3D 星盘演示（ASTROCHART 视觉复刻，自动循环；高亮当前太阳星座） */}
      <ZodiacAnim activeSign={shown?.name} />

      <div className="ht-card mb-5 p-4">
        <div className="flex flex-wrap items-end gap-2">
          <label className="flex flex-col gap-1">
            <span className="text-[11px] text-muted-foreground">出生日期</span>
            <input
              type="date"
              className="ht-input !w-auto"
              value={birthday}
              onChange={(e) => setBirthday(e.target.value)}
            />
          </label>
          <button className="ht-btn ht-btn-ghost" onClick={() => setBirthday('')} disabled={!birthday}>
            清空
          </button>
          <span className="ht-muted ml-auto">
            {fromBirthday ? `生日落在 ${fromBirthday.name}（${fromBirthday.en}）区间` : '也可以直接点下面的星座卡查看'}
          </span>
        </div>
      </div>

      {shown && (
        <section className="ht-card mb-5 p-6">
          <div className="flex flex-wrap items-baseline gap-2">
            <span className="text-[26px] font-semibold tracking-tight">{shown.name}</span>
            <span className="font-mono text-[12px] text-muted-foreground">{shown.en}</span>
            <span className={cn('rounded px-1.5 py-0.5 text-[11px]', ELEMENT_STYLE[shown.element])}>
              {shown.element}
            </span>
            <span className="ht-tag">守护星 {shown.ruler}</span>
          </div>
          <p className="ht-muted mt-1">
            {pad(shown.start[0])}月{pad(shown.start[1])}日 – {pad(shown.end[0])}月{pad(shown.end[1])}日
          </p>
          <div className="mt-3 flex flex-wrap gap-1.5">
            {shown.keywords.map((k) => (
              <span key={k} className="rounded-full border border-border/60 px-2.5 py-1 text-[12px]">
                {k}
              </span>
            ))}
          </div>
          <p className="mt-4 text-[13px] leading-relaxed">{shown.reading}</p>
          <div className="mt-3 rounded-lg border border-primary/25 bg-primary/[0.05] px-3 py-2 text-[13px] leading-relaxed">
            <span className="text-[11px] text-muted-foreground">一条可操作的提示 · </span>
            {shown.tip}
          </div>
        </section>
      )}

      <section className="ht-card p-4">
        <h2 className="mb-3 text-[14px] font-medium">十二星座</h2>
        <div className="grid grid-cols-2 gap-2 sm:grid-cols-3 lg:grid-cols-4">
          {SIGNS.map((s) => (
            <button
              key={s.name}
              onClick={() => setPicked(s)}
              className={cn(
                'flex flex-col items-start gap-1 rounded-lg border p-3 text-left transition-colors',
                picked?.name === s.name
                  ? 'border-primary/50 bg-primary/10'
                  : 'border-border/60 hover:border-primary/40 hover:bg-black/[0.03] dark:hover:bg-white/[0.04]',
              )}
            >
              <span className="flex items-center gap-1.5 text-[13px] font-medium">
                <Star size={13} strokeWidth={1.7} className="text-primary" />
                {s.name}
              </span>
              <span className="text-[10px] text-muted-foreground">
                {pad(s.start[0])}/{pad(s.start[1])} – {pad(s.end[0])}/{pad(s.end[1])}
              </span>
              <span className="text-[10px] text-muted-foreground/70">
                {s.element} · {s.ruler}
              </span>
            </button>
          ))}
        </div>
      </section>

      <p className="ht-muted mt-4 text-[11px] leading-relaxed">
        星座属娱乐内容：它不来自本站的证据条目体系，也不作为任何决策依据。
        需要可回查出处的判断，请用「首页检索 / 智能对话」；想看传统术数排盘，可用「奇门排盘 / 算卦」。
      </p>
    </div>
  )
}
