import { useState } from 'react'
import { BookOpen, Loader2, Search } from 'lucide-react'
import { cn } from '../lib/utils'
import { api } from '../api'
import ClassicsAnim from '../components/ClassicsAnim'

/**
 * 经典古籍页（/classics）
 *
 * 对接知识库 H/I/J/K 四个模块（周易经传 / 道德经 / 孙子兵法 / 战国策），
 * 检索走 Java 薄代理 → 本地 Python rag_server（FTS5 关键词 / BGE 向量混合）。
 * 页面只做检索与引证展示，不调大模型——每条结果都带 chunk 出处与许可标注。
 */

type ClassicMeta = {
  key: string
  module: string
  name: string
  seal: string
  intro: string
  stats: string
  examples: string[]
}

const CLASSICS: ClassicMeta[] = [
  {
    key: 'yi',
    module: 'H',
    name: '易经',
    seal: '易',
    intro: '六十四卦卦爻辞与彖、象、文言合条，另收繫辞 / 说卦 / 序卦 / 雜卦与八卦速查。',
    stats: '64 卦 · 十翼 · 82 条',
    examples: ['潜龙勿用', '亢龙有悔', '谦谦君子', '天行健君子以自强不息'],
  },
  {
    key: 'dao',
    module: 'I',
    name: '道德经',
    seal: '道',
    intro: '王弼本八十一章全文，上篇（道）下篇（德）分章收录，不含王弼注。',
    stats: '王弼本 · 81 章',
    examples: ['上善若水', '千里之行始于足下', '知人者智自知者明', '无为而无不为'],
  },
  {
    key: 'bing',
    module: 'J',
    name: '孙子兵法',
    seal: '兵',
    intro: '十三篇全文：计、作战、谋攻、形、势、虚实、军争、九变、行军、地形、九地、火攻、用间。',
    stats: '十三篇',
    examples: ['知己知彼', '不战而屈人之兵', '兵者诡道也', '置之死地而后生'],
  },
  {
    key: 'zhe',
    module: 'K',
    name: '战国策',
    seal: '策',
    intro: '士礼居丛书本三十三卷四百九十八篇全文，另附三十篇精读（原文 + 现代汉语导读）。',
    stats: '33 卷 · 498 篇 · 30 精读',
    examples: ['唐雎不辱使命', '画蛇添足', '狡兔三窟', '触龙说赵太后'],
  },
]

type Hit = {
  rank: number
  chunk_id: string
  module: string
  kind: string
  title: string
  body: string
  nchars: number
  source: string
  license: string
  score: number
}

const KIND_LABEL: Record<string, string> = {
  hexagram: '卦',
  wing: '十翼',
  trigram: '八卦',
  chapter: '篇章',
  piece: '策文',
  selected: '精读',
}

export default function Classics() {
  const [activeKey, setActiveKey] = useState(CLASSICS[0].key)
  const [query, setQuery] = useState('')
  const [mode, setMode] = useState<'keyword' | 'hybrid'>('keyword')
  const [hits, setHits] = useState<Hit[]>([])
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')
  const [searched, setSearched] = useState('')

  const current = CLASSICS.find((c) => c.key === activeKey) || CLASSICS[0]

  const doSearch = async (q: string, c: ClassicMeta = current) => {
    const text = q.trim()
    if (!text) return
    setQuery(text)
    setLoading(true)
    setError('')
    try {
      const res: any = await api('/api/htlb/rag/search', {
        q: text,
        module: c.module,
        topK: 6,
        mode,
      })
      setHits((res && res.hits) || [])
      setSearched(text)
    } catch (e: any) {
      setError(e?.message || '检索失败')
      setHits([])
    } finally {
      setLoading(false)
    }
  }

  const switchClassic = (c: ClassicMeta) => {
    setActiveKey(c.key)
    setHits([])
    setError('')
    setSearched('')
    setQuery('')
  }

  return (
    <div className="mx-auto max-w-3xl px-5 py-8 md:px-8">
      <section className="mb-6">
        <h1 className="text-2xl font-semibold tracking-tight">经典古籍</h1>
        <p className="ht-muted mt-1.5">
          易经 · 道德经 · 孙子兵法 · 战国策 · 本地知识库全文检索，逐条带出处引用，不调用大模型
        </p>
      </section>

      {/* 3D 四经环列演示（自动循环；高亮当前选中的经典） */}
      <ClassicsAnim activeKey={activeKey} />

      {/* 四经切换 */}
      <div className="mb-4 grid grid-cols-2 gap-2 sm:grid-cols-4">
        {CLASSICS.map((c) => (
          <button
            key={c.key}
            onClick={() => switchClassic(c)}
            className={cn(
              'flex flex-col items-center gap-0.5 rounded-lg border px-2 py-2.5 transition-colors',
              activeKey === c.key
                ? 'border-primary/50 bg-primary/10'
                : 'border-border/60 hover:border-primary/40 hover:bg-black/[0.03] dark:hover:bg-white/[0.04]',
            )}
          >
            <span className="flex items-center gap-1.5 text-[13px] font-medium">
              <span className="flex h-5 w-5 items-center justify-center rounded-full bg-amber-100 text-[11px] font-bold text-amber-800 dark:bg-amber-400/15 dark:text-amber-300">
                {c.seal}
              </span>
              {c.name}
            </span>
            <span className="text-[10px] text-muted-foreground/70">{c.stats}</span>
          </button>
        ))}
      </div>

      {/* 检索卡 */}
      <div className="ht-card mb-5 p-4">
        <p className="ht-muted mb-3 text-[12px] leading-relaxed">{current.intro}</p>
        <div className="flex gap-2">
          <div className="relative flex-1">
            <Search
              size={14}
              strokeWidth={1.7}
              className="pointer-events-none absolute left-2.5 top-1/2 -translate-y-1/2 text-muted-foreground/60"
            />
            <input
              className="ht-input !pl-8"
              placeholder={`在${current.name}中检索，如「${current.examples[0]}」`}
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              onKeyDown={(e) => {
                if (e.key === 'Enter') doSearch(query)
              }}
            />
          </div>
          <button
            className="ht-btn ht-btn-ghost"
            onClick={() => setMode(mode === 'keyword' ? 'hybrid' : 'keyword')}
            title="切换检索通道"
          >
            {mode === 'keyword' ? '关键词' : '混合语义'}
          </button>
          <button className="ht-btn" onClick={() => doSearch(query)} disabled={loading || !query.trim()}>
            {loading ? <Loader2 size={14} className="animate-spin" /> : <BookOpen size={14} />}
            检索
          </button>
        </div>
        <div className="mt-2.5 flex flex-wrap gap-1.5">
          {current.examples.map((ex) => (
            <button
              key={ex}
              onClick={() => doSearch(ex)}
              className="rounded-full border border-border/60 px-2.5 py-1 text-[11px] text-muted-foreground transition-colors hover:border-primary/40 hover:text-foreground"
            >
              {ex}
            </button>
          ))}
        </div>
      </div>

      {error && (
        <div className="mb-4 rounded-lg border border-red-300/50 bg-red-50 px-3 py-2 text-[12px] text-red-700 dark:border-red-500/30 dark:bg-red-500/10 dark:text-red-300">
          {error}
          <span className="ml-1 opacity-70">（本地 RAG 服务需在运行：tools/rag_server.py，5101）</span>
        </div>
      )}

      {/* 结果列表 */}
      {searched && !error && (
        <section className="mb-5">
          <h2 className="mb-2.5 text-[13px] font-medium">
            「{searched}」· {current.name} · 命中 {hits.length} 条
            {mode === 'hybrid' && <span className="ht-tag ml-1.5">混合语义</span>}
          </h2>
          {hits.length === 0 && !loading && (
            <p className="ht-muted rounded-lg border border-dashed border-border/60 px-4 py-6 text-center">
              没有命中文本，换个说法试试（支持同义词扩展，如「知己知彼」命中谋攻篇）
            </p>
          )}
          <div className="flex flex-col gap-2.5">
            {hits.map((h) => (
              <article key={h.chunk_id} className="ht-card p-4">
                <header className="flex flex-wrap items-center gap-2">
                  <span className="text-[13px] font-medium">{h.title}</span>
                  <span className="ht-tag">{KIND_LABEL[h.kind] || h.kind}</span>
                  <span className="ml-auto font-mono text-[10px] text-muted-foreground/60">
                    #{h.rank} · {h.score}
                  </span>
                </header>
                <p className="ht-brush mt-2.5 text-[17px] leading-[1.9]">{h.body}</p>
                <footer className="mt-3 border-t border-border/40 pt-2 text-[10px] leading-relaxed text-muted-foreground/60">
                  <span className="font-mono">{h.chunk_id}</span> · {h.source} · {h.license}
                </footer>
              </article>
            ))}
          </div>
        </section>
      )}

      <p className="ht-muted mt-4 text-[11px] leading-relaxed">
        四部经典原文为公共领域文本（维基文库录入版 CC BY-SA 4.0），战国策精读导读仅限本地研究使用。
        检索结果仅供引证与学习，不构成任何决策依据；需要结合命盘的解读请用「算卦 / 奇门排盘」，需要生活策略请用「首页检索 / 智能对话」。
      </p>
    </div>
  )
}
