import { useEffect, useMemo, useState } from 'react'
import { Loader2, Search, Sprout } from 'lucide-react'
import { cn } from '../lib/utils'

/**
 * 齐民要术页（/yaoshu）
 *
 * 数据源：datasets/qimin-yaoshu/qimin-yaoshu.txt（殆知阁古代文献 daizhigev20，GitHub 开源，
 * 北魏贾思勰《齐民要术》全文，10 卷 92 篇 + 序 + 杂说）。文本放 public/ 由前端按需 fetch，
 * 纯本地解析与检索，不调后端、不调大模型。
 *
 * 结构解析：原文件以「●」前缀分章 —— ●序 / ●杂说（卷首）、●卷一~●卷十（卷）、●XX第N（篇），
 * 其余行为段落，段内 [方括号] 为原书夹注（小字注），渲染为灰色行内小字。
 */

type Piece = {
  title: string
  kind: 'preface' | 'piece'
  lines: string[]
}

type Volume = {
  name: string
  pieces: Piece[]
}

function parseText(raw: string): { volumes: Volume[]; totalChars: number } {
  const volumes: Volume[] = []
  let curVol: Volume | null = null
  let curPiece: Piece | null = null

  const pushPiece = (p: Piece | null) => {
    if (p && p.lines.length >= 0) {
      if (curVol) curVol.pieces.push(p)
      else {
        curVol = { name: '卷首', pieces: [p] }
        volumes.push(curVol)
      }
    }
  }

  for (const rawLine of raw.split(/\r?\n/)) {
    const line = rawLine.trim()
    if (!line || line.startsWith('齐民要术')) continue
    if (line.startsWith('●')) {
      const t = line.slice(1).trim()
      if (/^卷[一二三四五六七八九十]+$/.test(t)) {
        pushPiece(curPiece)
        curPiece = null
        curVol = { name: t, pieces: [] }
        volumes.push(curVol)
      } else {
        pushPiece(curPiece)
        curPiece = { title: t, kind: t === '序' || t === '杂说' ? 'preface' : 'piece', lines: [] }
      }
    } else if (curPiece) {
      curPiece.lines.push(line)
    }
  }
  pushPiece(curPiece)

  // 卷内序号连续性校验不做（残卷/异本可能跳号），只把「卷首」排最前（parse 顺序已保证）
  const totalChars = volumes.reduce(
    (n, v) => n + v.pieces.reduce((m, p) => m + p.lines.join('').length, 0),
    0,
  )
  return { volumes, totalChars }
}

/** 段落渲染：[夹注] → 灰色小字；query 命中 → mark 高亮 */
function renderPara(text: string, query: string) {
  const parts = text.split(/(\[[^\]]*\])/g)
  return parts.map((seg, i) => {
    if (seg.startsWith('[') && seg.endsWith(']')) {
      return (
        <span key={i} className="mx-0.5 align-middle text-[11px] leading-none text-muted-foreground/55">
          〔{seg.slice(1, -1)}〕
        </span>
      )
    }
    if (query) {
      const idx = seg.toLowerCase().indexOf(query.toLowerCase())
      if (idx >= 0) {
        return (
          <span key={i}>
            {seg.slice(0, idx)}
            <mark className="rounded bg-amber-200/70 px-0.5 text-inherit dark:bg-amber-400/30">
              {seg.slice(idx, idx + query.length)}
            </mark>
            {seg.slice(idx + query.length)}
          </span>
        )
      }
    }
    return <span key={i}>{seg}</span>
  })
}

export default function Yaoshu() {
  const [raw, setRaw] = useState('')
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [sel, setSel] = useState({ vol: 0, piece: 0 })
  const [query, setQuery] = useState('')
  const [searched, setSearched] = useState('')

  useEffect(() => {
    fetch('qimin-yaoshu.txt')
      .then((r) => {
        if (!r.ok) throw new Error(`HTTP ${r.status}`)
        return r.text()
      })
      .then((t) => setRaw(t))
      .catch((e) => setError(e?.message || '数据加载失败'))
      .finally(() => setLoading(false))
  }, [])

  const { volumes, totalChars } = useMemo(() => parseText(raw), [raw])
  const flatPieces = useMemo(
    () =>
      volumes.flatMap((v, vi) => v.pieces.map((p, pi) => ({ vol: vi, piece: pi, ...p, volName: v.name }))),
    [volumes],
  )

  const cur = volumes[sel.vol]?.pieces[sel.piece]

  // 全文检索：篇名或正文命中
  type SearchHit = (typeof flatPieces)[number] & { ctx: string }
  const results = useMemo(() => {
    const q = searched.trim()
    if (!q) return null
    const hits: SearchHit[] = []
    for (const p of flatPieces) {
      const hitLine = p.lines.find((l) => l.toLowerCase().includes(q))
      if (!hitLine && !p.title.toLowerCase().includes(q)) continue
      const idx = hitLine ? hitLine.toLowerCase().indexOf(q) : -1
      const ctx = hitLine && idx >= 0 ? hitLine.slice(Math.max(0, idx - 22), idx + q.length + 30) : ''
      hits.push({ ...p, ctx })
    }
    return hits
  }, [searched, flatPieces])

  const pieceCount = flatPieces.filter((p) => p.kind === 'piece').length
  const volCount = volumes.filter((v) => v.name !== '卷首').length

  return (
    <div className="mx-auto max-w-6xl px-5 py-8 md:px-8">
      <section className="mb-6">
        <h1 className="flex items-center gap-2 text-2xl font-semibold tracking-tight">
          <Sprout size={20} className="text-emerald-600" />
          齐民要术
          <span className="text-[13px] font-normal text-muted-foreground">后魏 · 贾思勰</span>
        </h1>
        <p className="ht-muted mt-1.5">
          中国现存最早最完整的综合性农书，10 卷 92 篇：起自耕农，终于醯醢，资生之业靡不毕书 ·
          纯本地全文检索，不调大模型
        </p>
      </section>

      {loading && (
        <div className="ht-card flex items-center justify-center gap-2 p-10 text-[13px] text-muted-foreground">
          <Loader2 size={15} className="animate-spin" /> 正在载入全书（430 KB）…
        </div>
      )}
      {error && (
        <div className="mb-4 rounded-lg border border-red-300/50 bg-red-50 px-3 py-2 text-[12px] text-red-700 dark:border-red-500/30 dark:bg-red-500/10 dark:text-red-300">
          数据加载失败：{error}
        </div>
      )}

      {!loading && !error && (
        <>
          {/* 搜索 + 统计 */}
          <div className="ht-card mb-5 p-4">
            <div className="flex flex-wrap items-center gap-3">
              <div className="relative min-w-[220px] flex-1">
                <Search
                  size={14}
                  strokeWidth={1.7}
                  className="pointer-events-none absolute left-2.5 top-1/2 -translate-y-1/2 text-muted-foreground/60"
                />
                <input
                  className="ht-input !pl-8"
                  placeholder="全书检索，如「耕田」「养羊」「酿酒」「造曲」…"
                  value={query}
                  onChange={(e) => setQuery(e.target.value)}
                  onKeyDown={(e) => {
                    if (e.key === 'Enter') {
                      setSearched(query)
                      setSel({ vol: 0, piece: 0 })
                    }
                  }}
                />
              </div>
              <span className="font-mono text-[11px] text-muted-foreground/70">
                {volCount} 卷 · {pieceCount} 篇 · 约 {Math.round(totalChars / 1000)}k 字
              </span>
            </div>
          </div>

          {/* 检索结果 */}
          {searched && results && (
            <section className="mb-5">
              <h2 className="mb-2.5 text-[13px] font-medium">
                「{searched}」命中 {results.length} 篇
              </h2>
              <div className="flex flex-col gap-2">
                {results.slice(0, 20).map((r) => (
                  <button
                    key={`${r.volName}-${r.title}`}
                    onClick={() => {
                      setSel({ vol: r.vol, piece: r.piece })
                      setSearched('')
                      setQuery(searched)
                      window.scrollTo({ top: 0 })
                    }}
                    className="ht-card p-3.5 text-left transition-colors hover:border-primary/40"
                  >
                    <span className="flex items-center gap-2 text-[13px] font-medium">
                      {r.title}
                      <span className="ht-tag">{r.volName}</span>
                    </span>
                    {r.ctx && (
                      <p className="mt-1.5 line-clamp-2 text-[12px] leading-relaxed text-muted-foreground">
                        …{renderPara(r.ctx, searched)}…
                      </p>
                    )}
                  </button>
                ))}
                {results.length === 0 && (
                  <p className="ht-muted rounded-lg border border-dashed border-border/60 px-4 py-6 text-center">
                    没有命中，试试「谷」「蚕」「枣」「酱」等单字
                  </p>
                )}
              </div>
            </section>
          )}

          {/* 目录 + 阅读区 */}
          <div className="flex flex-col gap-4 md:flex-row">
            <aside className="shrink-0 md:w-56">
              <div className="ht-card flex max-h-[68vh] flex-col gap-0.5 overflow-y-auto p-2 md:sticky md:top-2">
                {volumes.map((v, vi) => (
                  <div key={v.name}>
                    <div className="mt-1.5 px-2 py-1 text-[11px] font-semibold tracking-wider text-muted-foreground/70">
                      {v.name}
                    </div>
                    {v.pieces.map((p, pi) => (
                      <button
                        key={p.title}
                        onClick={() => {
                          setSel({ vol: vi, piece: pi })
                          window.scrollTo({ top: 0 })
                        }}
                        className={cn(
                          'block w-full truncate rounded-md px-2 py-1.5 text-left text-[12.5px] transition-colors',
                          sel.vol === vi && sel.piece === pi
                            ? 'bg-primary/10 font-medium text-primary'
                            : 'text-foreground/80 hover:bg-black/[0.04] dark:hover:bg-white/[0.06]',
                        )}
                      >
                        {p.title}
                      </button>
                    ))}
                  </div>
                ))}
              </div>
            </aside>

            <article className="ht-card min-w-0 flex-1 p-6 md:p-8">
              {cur && (
                <>
                  <header className="mb-5 border-b border-border/40 pb-3">
                    <h2 className="ht-brush text-xl font-semibold tracking-wide">{cur.title}</h2>
                    <p className="mt-1 font-mono text-[10px] text-muted-foreground/60">
                      {volumes[sel.vol].name} · 后魏高阳太守贾思勰撰
                    </p>
                  </header>
                  <div className="ht-brush flex flex-col gap-3.5 text-[15.5px] leading-[2.05] text-foreground/90">
                    {cur.lines.map((l, i) => (
                      <p key={i}>{renderPara(l, searched ? '' : query.trim())}</p>
                    ))}
                  </div>
                </>
              )}
            </article>
          </div>

          <p className="ht-muted mt-4 text-[11px] leading-relaxed">
            原文来源：殆知阁古代文献（daizhigev20，GitHub 开源）；段内〔小字〕为原书夹注。
            内容为北魏农学文献，仅供阅读与检索，现代农业实践请以当代农技规范为准。
          </p>
        </>
      )}
    </div>
  )
}
