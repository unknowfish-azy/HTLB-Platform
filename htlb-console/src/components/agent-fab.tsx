import { useEffect, useRef, useState, type MouseEvent } from 'react'
import { useLocation, useNavigate } from 'react-router-dom'
import {
  Bot,
  X,
  Send,
  MessageCircle,
  ClipboardList,
  Calculator,
  Radar,
  Compass,
  Database,
} from 'lucide-react'
import { CircleMenu } from '@/components/ui/circle-menu'
import { api, postApi } from '@/api'
import { cn } from '@/lib/utils'

/**
 * 智能体悬浮球（AgentFab）
 *
 * 基于 shadcn 结构下的 CircleMenu（/components/ui/circle-menu.tsx）封装：
 * - 悬浮球可拖动：按住拖拽跟随，松手落点固定（位置持久化到 localStorage）
 * - 拖到屏幕左/右缘自动「停靠」半隐藏，点一下停靠球恢复原位
 * - 悬停出现 × 可彻底隐藏，屏幕右缘保留一个细小的唤回把手
 * - 菜单项分两类：站内路由（决策/算账/雷达/奇门/RAG）与「智能问答」
 * - 「智能问答」打开对话抽屉，对接后端 /api/htlb/mini/chat（带历史、引用、工具回显）
 */

type AgentItem = { label: string; icon: React.ReactNode; href: string }

const AGENT_ITEMS: AgentItem[] = [
  { label: '智能问答', icon: <MessageCircle size={16} />, href: '#chat' },
  { label: '决策记录', icon: <ClipboardList size={16} />, href: '/decisions' },
  { label: '算账', icon: <Calculator size={16} />, href: '/calc' },
  { label: '时效雷达', icon: <Radar size={16} />, href: '/radar' },
  { label: '奇门排盘', icon: <Compass size={16} />, href: '/qimen' },
  { label: 'RAG 检索', icon: <Database size={16} />, href: '/rag' },
]

const SUGGESTIONS = ['今年适合换工作吗', '被裁了怎么办', '押金不退怎么处理']

// —— 拖动 / 停靠 / 隐藏 ——
/** 悬浮球容器尺寸（与 CircleMenu 的 containerSize 一致） */
const FAB_SIZE = 250
/** 触发球直径 */
const FAB_BALL = 48
/** 松手时球心距左/右边缘小于该值 → 停靠半隐藏 */
const DOCK_SNAP = 28
const POS_KEY = 'htlb_fab_pos'
const DOCK_KEY = 'htlb_fab_docked'
const HIDDEN_KEY = 'htlb_fab_hidden'

type FabPos = { x: number; y: number }
type FabDock = 'left' | 'right' | null

/** 把球心限制在视口内（球半径留白），返回容器左上角坐标 */
function clampBall(cx: number, cy: number): FabPos {
  const x = Math.min(Math.max(cx, FAB_BALL / 2), window.innerWidth - FAB_BALL / 2)
  const y = Math.min(Math.max(cy, FAB_BALL / 2), window.innerHeight - FAB_BALL / 2)
  return { x: x - FAB_SIZE / 2, y: y - FAB_SIZE / 2 }
}

type MiniCitation = {
  rank?: number
  title?: string
  source?: string
  grade?: string
}

type MiniChatResp = {
  content?: string
  model?: string
  citations?: MiniCitation[]
  tools?: string[]
  elapsedMs?: number
}

type ChatMsg = {
  role: 'user' | 'assistant'
  content: string
  citations?: MiniCitation[]
  tools?: string[]
  model?: string
  elapsedMs?: number
  error?: boolean
}

const GREETING: ChatMsg = {
  role: 'assistant',
  content:
    '我是 HTLB 智能体。可以问我「该不该做」类问题——我会检索 765 条带证据等级的建议，并给出可回查的出处。',
}

export default function AgentFab() {
  const navigate = useNavigate()
  const location = useLocation()
  const [chatOpen, setChatOpen] = useState(false)
  const [msgs, setMsgs] = useState<ChatMsg[]>([GREETING])
  const [input, setInput] = useState('')
  const [sending, setSending] = useState(false)
  const [status, setStatus] = useState<{
    available?: boolean
    status?: string
    detail?: string
    model?: string
  } | null>(null)
  const listRef = useRef<HTMLDivElement>(null)

  // —— 拖动 / 停靠 / 隐藏状态 ——
  const [pos, setPos] = useState<FabPos>(() => {
    try {
      const raw = localStorage.getItem(POS_KEY)
      const p = raw ? (JSON.parse(raw) as FabPos) : null
      if (p && typeof p.x === 'number' && typeof p.y === 'number') return p
    } catch {
      /* 忽略损坏的持久化数据 */
    }
    return { x: window.innerWidth - FAB_SIZE - 32, y: window.innerHeight - FAB_SIZE - 32 }
  })
  const [docked, setDocked] = useState<FabDock>(() => (localStorage.getItem(DOCK_KEY) as FabDock) || null)
  const [hidden, setHidden] = useState(() => localStorage.getItem(HIDDEN_KEY) === '1')
  const dragRef = useRef<{ id: number; sx: number; sy: number; ox: number; oy: number; moved: boolean } | null>(null)
  const draggedRef = useRef(false)

  useEffect(() => {
    localStorage.setItem(POS_KEY, JSON.stringify(pos))
  }, [pos])
  useEffect(() => {
    if (docked) localStorage.setItem(DOCK_KEY, docked)
    else localStorage.removeItem(DOCK_KEY)
  }, [docked])
  useEffect(() => {
    if (hidden) localStorage.setItem(HIDDEN_KEY, '1')
    else localStorage.removeItem(HIDDEN_KEY)
  }, [hidden])

  // 窗口尺寸变化时把球拉回视口内
  useEffect(() => {
    const onResize = () => setPos((p) => clampBall(p.x + FAB_SIZE / 2, p.y + FAB_SIZE / 2))
    window.addEventListener('resize', onResize)
    return () => window.removeEventListener('resize', onResize)
  }, [])

  // 抽屉打开时探测智能体运行时状态
  useEffect(() => {
    if (!chatOpen) return
    let alive = true
    api('/api/htlb/mini/status')
      .then((s) => {
        if (alive) setStatus(s || null)
      })
      .catch(() => {
        if (alive) setStatus(null)
      })
    return () => {
      alive = false
    }
  }, [chatOpen])

  // 消息滚动到底部
  useEffect(() => {
    if (!chatOpen) return
    const el = listRef.current
    if (el) el.scrollTop = el.scrollHeight
  }, [msgs, chatOpen])

  // Esc 关闭抽屉
  useEffect(() => {
    if (!chatOpen) return
    const onKey = (e: KeyboardEvent) => {
      if (e.key === 'Escape') setChatOpen(false)
    }
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [chatOpen])

  const send = async (text: string) => {
    const q = text.trim()
    if (!q || sending) return
    setInput('')
    setMsgs((m) => [...m, { role: 'user', content: q }])
    setSending(true)
    try {
      const history = msgs
        .filter((m) => !m.error)
        .slice(-12)
        .map((m) => ({ role: m.role, content: m.content }))
      const resp = (await postApi('/api/htlb/mini/chat', { message: q, history })) as MiniChatResp | null
      setMsgs((m) => [
        ...m,
        {
          role: 'assistant',
          content: resp?.content || '（智能体没有返回内容，请换个问法试试）',
          citations: resp?.citations,
          tools: resp?.tools,
          model: resp?.model,
          elapsedMs: resp?.elapsedMs,
        },
      ])
    } catch (e) {
      setMsgs((m) => [
        ...m,
        { role: 'assistant', content: '调用失败: ' + (e as Error).message, error: true },
      ])
    } finally {
      setSending(false)
    }
  }

  // —— 拖动：按住任意位置拖拽，移动超过阈值才算拖动（否则保持原点击语义） ——
  const onFabPointerDown = (e: React.PointerEvent<HTMLDivElement>) => {
    if (e.button !== 0 || (e.target as HTMLElement).closest('[data-fab-no-drag]')) return
    draggedRef.current = false
    dragRef.current = { id: e.pointerId, sx: e.clientX, sy: e.clientY, ox: pos.x, oy: pos.y, moved: false }
  }

  const onFabPointerMove = (e: React.PointerEvent<HTMLDivElement>) => {
    const s = dragRef.current
    if (!s || s.id !== e.pointerId) return
    const dx = e.clientX - s.sx
    const dy = e.clientY - s.sy
    if (!s.moved) {
      if (Math.hypot(dx, dy) < 5) return
      s.moved = true
      // 移动后才捕获指针：未移动的松手仍是普通点击（菜单照常展开）
      try {
        e.currentTarget.setPointerCapture(s.id)
      } catch {
        /* 指针可能已释放 */
      }
    }
    setPos(clampBall(s.ox + FAB_SIZE / 2 + dx, s.oy + FAB_SIZE / 2 + dy))
  }

  const onFabPointerUp = (e: React.PointerEvent<HTMLDivElement>) => {
    const s = dragRef.current
    dragRef.current = null
    if (!s || s.id !== e.pointerId || !s.moved) return
    draggedRef.current = true
    const cx = s.ox + FAB_SIZE / 2 + (e.clientX - s.sx)
    const cy = s.oy + FAB_SIZE / 2 + (e.clientY - s.sy)
    const free = clampBall(cx, cy)
    if (cx <= DOCK_SNAP) {
      setDocked('left')
      setPos({ x: 2 - FAB_SIZE / 2, y: free.y })
    } else if (cx >= window.innerWidth - DOCK_SNAP) {
      setDocked('right')
      setPos({ x: window.innerWidth - 2 - FAB_SIZE / 2, y: free.y })
    } else {
      setDocked(null)
      setPos(free)
    }
  }

  // 停靠 → 恢复：球心往视口内收回一段距离
  const undock = () => {
    const cx = pos.x + FAB_SIZE / 2
    const target = docked === 'left' ? Math.max(cx, 140) : Math.min(cx, window.innerWidth - 140)
    setPos(clampBall(target, pos.y + FAB_SIZE / 2))
    setDocked(null)
  }

  // CircleMenu 内部只认 <a href>，这里在捕获阶段接管点击：
  // 拖动后的点击 → 吞掉；停靠态点击 → 先恢复；'#chat' → 打开对话抽屉；'/' 开头 → 走 SPA 路由
  const onCaptureClick = (e: MouseEvent<HTMLDivElement>) => {
    if (draggedRef.current) {
      draggedRef.current = false
      e.preventDefault()
      e.stopPropagation()
      return
    }
    if (docked) {
      if ((e.target as HTMLElement).closest('[data-fab-no-drag]')) return
      e.preventDefault()
      e.stopPropagation()
      undock()
      return
    }
    const anchor = (e.target as HTMLElement).closest('a')
    if (!anchor) return
    const href = anchor.getAttribute('href') || ''
    if (href === '#chat') {
      e.preventDefault()
      setChatOpen(true)
      return
    }
    if (href.startsWith('/')) {
      e.preventDefault()
      navigate(href)
    }
  }

  const online = !!status?.available && status?.status === 'ready'

  return (
    <>
      {/* 径向菜单悬浮球：可拖动 / 拖到边缘停靠半隐藏 / 悬停 × 隐藏；路由变化时重挂载为收起态 */}
      {!chatOpen && !hidden && (
        <div
          className="group pointer-events-none fixed z-40 touch-none select-none"
          style={{ left: pos.x, top: pos.y }}
          onPointerDown={onFabPointerDown}
          onPointerMove={onFabPointerMove}
          onPointerUp={onFabPointerUp}
          onClickCapture={onCaptureClick}
        >
          <CircleMenu
            key={location.pathname}
            items={AGENT_ITEMS}
            openIcon={<Bot size={18} className="text-background" />}
            closeIcon={<X size={18} className="text-background" />}
          />
          {/* 悬停出现的隐藏按钮（球右上角） */}
          <button
            data-fab-no-drag
            onClick={() => setHidden(true)}
            title="隐藏悬浮球"
            aria-label="隐藏悬浮球"
            className="pointer-events-auto absolute z-50 flex h-5 w-5 items-center justify-center rounded-full border border-border/60 bg-card text-muted-foreground opacity-0 shadow-sm transition-opacity hover:text-foreground group-hover:opacity-100"
            style={{ left: FAB_SIZE / 2 + 7, top: FAB_SIZE / 2 - 27 }}
          >
            <X size={11} strokeWidth={2} />
          </button>
        </div>
      )}

      {/* 彻底隐藏后的唤回把手：贴屏幕右缘的半透明小按钮 */}
      {hidden && !chatOpen && (
        <button
          onClick={() => setHidden(false)}
          title="唤出智能体悬浮球"
          aria-label="唤出智能体悬浮球"
          className="fixed right-0 top-1/2 z-40 flex -translate-y-1/2 items-center rounded-l-lg border border-r-0 border-border/60 bg-card/80 p-1.5 text-muted-foreground opacity-50 shadow-sm backdrop-blur transition-opacity hover:opacity-100"
        >
          <Bot size={14} />
        </button>
      )}

      {/* 智能问答对话抽屉 */}
      {chatOpen && (
        <div className="fixed bottom-6 right-6 z-[60] flex h-[520px] max-h-[calc(100vh-3rem)] w-[380px] max-w-[calc(100vw-3rem)] flex-col overflow-hidden rounded-xl border border-border/60 bg-card shadow-2xl">
          <div className="flex h-12 shrink-0 items-center gap-2 border-b border-border/50 px-4">
            <div className="flex h-6 w-6 items-center justify-center rounded-full bg-primary/10 text-primary">
              <Bot size={14} strokeWidth={1.8} />
            </div>
            <span className="text-[13px] font-medium">智能体问答</span>
            <span
              className={cn(
                'flex items-center gap-1 rounded-full px-1.5 py-0.5 text-[10px]',
                online ? 'bg-emerald-100 text-emerald-700 dark:bg-emerald-500/20 dark:text-emerald-300' : 'bg-black/5 text-muted-foreground dark:bg-white/10',
              )}
              title={status?.detail || (online ? '本地模型就绪' : '后端智能体未就绪')}
            >
              <span className={cn('h-1.5 w-1.5 rounded-full', online ? 'bg-emerald-500' : 'bg-zinc-400')} />
              {online ? '在线' : '未就绪'}
            </span>
            <button
              onClick={() => setChatOpen(false)}
              className="ml-auto rounded-md p-1 text-muted-foreground hover:bg-black/5 hover:text-foreground dark:hover:bg-white/10"
              aria-label="关闭问答"
            >
              <X size={15} strokeWidth={1.8} />
            </button>
          </div>

          <div ref={listRef} className="flex-1 overflow-y-auto px-4 py-3 [&::-webkit-scrollbar]:hidden [-ms-overflow-style:none] [scrollbar-width:none]">
            <div className="flex flex-col gap-3">
              {msgs.map((m, i) => (
                <div key={i} className={cn('flex flex-col', m.role === 'user' ? 'items-end' : 'items-start')}>
                  <div
                    className={cn(
                      'max-w-[85%] rounded-lg px-3 py-2 text-[13px] leading-relaxed whitespace-pre-wrap break-words',
                      m.role === 'user'
                        ? 'bg-primary text-primary-foreground'
                        : m.error
                          ? 'bg-red-50 text-red-700 dark:bg-red-500/10 dark:text-red-300'
                          : 'bg-black/[0.04] text-foreground dark:bg-white/[0.06]',
                    )}
                  >
                    {m.content}
                    {m.tools && m.tools.length > 0 && (
                      <div className="mt-1.5 flex flex-wrap gap-1">
                        {m.tools.map((t) => (
                          <span key={t} className="ht-tag">
                            {t}
                          </span>
                        ))}
                      </div>
                    )}
                    {m.citations && m.citations.length > 0 && (
                      <div className="mt-2 flex flex-col gap-0.5 border-t border-border/40 pt-1.5">
                        {m.citations.slice(0, 4).map((c, ci) => (
                          <div key={ci} className="text-[11px] text-muted-foreground">
                            <span className="text-primary">[{c.rank ?? ci + 1}]</span> {c.title}
                            {c.source ? ` · ${c.source}` : ''}
                            {c.grade ? ` · ${c.grade}` : ''}
                          </div>
                        ))}
                      </div>
                    )}
                  </div>
                </div>
              ))}
              {sending && (
                <div className="flex items-center gap-1.5 text-[12px] text-muted-foreground">
                  <span className="h-1.5 w-1.5 animate-pulse rounded-full bg-muted-foreground" />
                  <span className="h-1.5 w-1.5 animate-pulse rounded-full bg-muted-foreground [animation-delay:150ms]" />
                  <span className="h-1.5 w-1.5 animate-pulse rounded-full bg-muted-foreground [animation-delay:300ms]" />
                  思考中
                </div>
              )}
            </div>
          </div>

          {msgs.length <= 1 && (
            <div className="flex shrink-0 flex-wrap gap-1.5 px-4 pb-2">
              {SUGGESTIONS.map((s) => (
                <button
                  key={s}
                  onClick={() => send(s)}
                  disabled={sending}
                  className="rounded-full border border-border/60 px-2.5 py-1 text-[11px] text-muted-foreground transition-colors hover:text-foreground hover:border-primary/40 disabled:opacity-50"
                >
                  {s}
                </button>
              ))}
            </div>
          )}

          <div className="flex shrink-0 items-center gap-2 border-t border-border/50 p-3">
            <input
              autoFocus
              value={input}
              maxLength={2000}
              onChange={(e) => setInput(e.target.value)}
              onKeyDown={(e) => {
                if (e.key === 'Enter' && !e.shiftKey) {
                  e.preventDefault()
                  send(input)
                }
              }}
              placeholder="问一个「该不该做」的问题…"
              className="ht-input"
            />
            <button
              onClick={() => send(input)}
              disabled={!input.trim() || sending}
              className="ht-btn ht-btn-primary shrink-0 !px-2.5"
              aria-label="发送"
            >
              <Send size={15} strokeWidth={1.8} />
            </button>
          </div>
        </div>
      )}
    </>
  )
}
