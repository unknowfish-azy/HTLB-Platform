import { useEffect, useRef, useState } from 'react'
import { Send, Eraser } from 'lucide-react'
import { api, postApi } from '../api'
import { cn } from '../lib/utils'
import { CHAT_ROLES, useChatRole, type ChatRole } from '../context/ChatRoleContext'
import DunDun3D from '../components/DunDun3D'

/**
 * 智能体对话页（/chat）
 *
 * 与右下角悬浮球抽屉共用后端 /api/htlb/mini/chat（带历史、引用、工具回显），
 * 区别在于：这里按「聊天角色」分线程——角色由头部 MessageDock 全局切换，
 * 每个角色独立的会话历史持久化在 localStorage。
 *
 * 数字人形象：每个聊天角色一张专属立绘（public/characters/，Q 版 3D 盲盒风，贴近各自功能），
 * 状态驱动 CSS 动效——发送时摇摆（wave）、等待回复时弹跳（talk）、空闲呼吸浮动（idle）。
 */

type MiniCitation = {
  rank?: number
  title?: string
  source?: string
  sourceUrl?: string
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

/** 角色形象动作状态（DunDun3D 内部处理动画，此处仅作类型定义） */
type AvatarMood = 'idle' | 'wave' | 'talk'

const AVATAR_CSS = `
@keyframes ch-float{0%,100%{transform:translateY(0) scale(1.12)}50%{transform:translateY(-4px) scale(1.12)}}
@keyframes ch-wave{0%,100%{transform:scale(1.12) rotate(-4deg)}50%{transform:scale(1.12) rotate(4deg)}}
@keyframes ch-talk{0%,100%{transform:scale(1.12) translateY(0)}50%{transform:scale(1.12) translateY(-3px)}}
.ch-idle{animation:ch-float 3.2s ease-in-out infinite}
.ch-wave{animation:ch-wave .9s ease-in-out infinite}
.ch-talk{animation:ch-talk .7s ease-in-out infinite}
@media (prefers-reduced-motion:reduce){.ch-idle,.ch-wave,.ch-talk{animation:none}}
`

const THREADS_KEY = 'htlb_chat_threads_v1'
const HISTORY_LIMIT = 12
const STORE_LIMIT = 50

function loadThreads(): Record<string, ChatMsg[]> {
  try {
    const raw = localStorage.getItem(THREADS_KEY)
    if (raw) return JSON.parse(raw) as Record<string, ChatMsg[]>
  } catch {
    /* 忽略损坏的持久化数据 */
  }
  return {}
}

function greetingMsg(role: ChatRole): ChatMsg {
  return { role: 'assistant', content: role.greeting }
}

export default function ChatPage() {
  const { role, setRole, pending, setPending } = useChatRole()
  const [threads, setThreads] = useState<Record<string, ChatMsg[]>>(loadThreads)
  const [input, setInput] = useState('')
  const [sending, setSending] = useState(false)
  const [avatar, setAvatar] = useState<AvatarMood>('idle')
  const avatarTimer = useRef<ReturnType<typeof setTimeout> | null>(null)
  const [status, setStatus] = useState<{
    available?: boolean
    status?: string
    detail?: string
    model?: string
  } | null>(null)
  const listRef = useRef<HTMLDivElement>(null)

  const msgs = threads[role.id] || [greetingMsg(role)]

  useEffect(() => {
    localStorage.setItem(THREADS_KEY, JSON.stringify(threads))
  }, [threads])

  // 进入页面时探测智能体运行时状态
  useEffect(() => {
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
  }, [])

  // 消息滚动到底部
  useEffect(() => {
    const el = listRef.current
    if (el) el.scrollTop = el.scrollHeight
  }, [msgs, role.id])

  const send = async (text: string) => {
    const q = text.trim()
    if (!q || sending) return
    setInput('')
    // 数字人动作：打招呼（wave）→ 讲解（talk）→ 待机（idle）
    // 序列统一在 finally 调度（wave≥1.6s → talk 1.1s → idle），快回复时也完整可见
    const t0 = Date.now()
    setAvatar('wave')
    const base = threads[role.id] || [greetingMsg(role)]
    const userMsg: ChatMsg = { role: 'user', content: q }
    setThreads((t) => ({ ...t, [role.id]: [...(t[role.id] || [greetingMsg(role)]), userMsg] }))
    setSending(true)
    try {
      const history = base
        .filter((m) => !m.error)
        .slice(-HISTORY_LIMIT)
        .map((m) => ({ role: m.role, content: m.content }))
      const resp = (await postApi('/api/htlb/mini/chat', { message: q, history, roleName: role.name })) as MiniChatResp | null
      const assistantMsg: ChatMsg = {
        role: 'assistant',
        content: resp?.content || '（智能体没有返回内容，请换个问法试试）',
        citations: resp?.citations,
        tools: resp?.tools,
        model: resp?.model,
        elapsedMs: resp?.elapsedMs,
      }
      setThreads((t) => ({
        ...t,
        [role.id]: [...(t[role.id] || [greetingMsg(role)]), assistantMsg].slice(-STORE_LIMIT),
      }))
    } catch (e) {
      const errMsg: ChatMsg = {
        role: 'assistant',
        content: '调用失败: ' + (e as Error).message,
        error: true,
      }
      setThreads((t) => ({
        ...t,
        [role.id]: [...(t[role.id] || [greetingMsg(role)]), errMsg],
      }))
    } finally {
      setSending(false)
      const waitTalk = Math.max(0, 1600 - (Date.now() - t0))
      if (avatarTimer.current) clearTimeout(avatarTimer.current)
      avatarTimer.current = setTimeout(() => {
        setAvatar('talk')
        avatarTimer.current = setTimeout(() => setAvatar('idle'), 1100)
      }, waitTalk)
    }
  }

  // 消费头部 dock 发来的快速消息
  useEffect(() => {
    if (!pending) return
    const m = pending
    setPending(null)
    send(m)
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [pending])

  const clearThread = () => {
    setThreads((t) => ({ ...t, [role.id]: [greetingMsg(role)] }))
  }

  const online = !!status?.available && status?.status === 'ready'

  return (
    <div className="relative mx-auto flex h-full w-full max-w-3xl flex-col px-5 pt-5 md:px-8">
      {/* 页头：角色切换 + 状态 */}
      <div className="mb-3 flex flex-wrap items-center gap-2">
        <h1 className="mr-1 text-[15px] font-semibold tracking-tight">智能对话</h1>
        {CHAT_ROLES.map((r) => (
          <button
            key={r.id}
            onClick={() => setRole(r)}
            title={r.greeting}
            className={cn(
              'flex items-center gap-1.5 rounded-full border px-2.5 py-1 text-[12px] transition-colors',
              r.id === role.id
                ? 'border-primary/40 bg-primary/10 font-medium text-foreground'
                : 'border-border/60 text-muted-foreground hover:text-foreground',
            )}
          >
            <span className="text-[13px] leading-none">{r.emoji}</span>
            {r.name}
            <span className={cn('h-1.5 w-1.5 rounded-full', r.online ? 'bg-emerald-500' : 'bg-zinc-400')} />
          </button>
        ))}
        <span
          className={cn(
            'ml-auto flex items-center gap-1 rounded-full px-1.5 py-0.5 text-[10px]',
            online
              ? 'bg-emerald-100 text-emerald-700 dark:bg-emerald-500/20 dark:text-emerald-300'
              : 'bg-black/5 text-muted-foreground dark:bg-white/10',
          )}
          title={status?.detail || (online ? '本地模型就绪' : '后端智能体未就绪')}
        >
          <span className={cn('h-1.5 w-1.5 rounded-full', online ? 'bg-emerald-500' : 'bg-zinc-400')} />
          {online ? '在线' : '未就绪'}
        </span>
        <button
          onClick={clearThread}
          className="flex items-center gap-1 rounded-md p-1.5 text-muted-foreground hover:bg-black/5 hover:text-foreground dark:hover:bg-white/10"
          title="清空当前角色对话"
          aria-label="清空当前角色对话"
        >
          <Eraser size={14} />
        </button>
      </div>

      {/* 消息区 */}
      <style>{AVATAR_CSS}</style>
      <div
        ref={listRef}
        className="relative flex-1 overflow-y-auto px-1 pb-3 [&::-webkit-scrollbar]:hidden [-ms-overflow-style:none] [scrollbar-width:none]"
      >
        <div className="relative z-10 flex flex-col gap-3">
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

      {/* 建议 + 输入区 */}
      {msgs.length <= 1 && (
        <div className="flex shrink-0 flex-wrap gap-1.5 pb-2">
          {role.suggestions.map((s) => (
            <button
              key={s}
              onClick={() => send(s)}
              disabled={sending}
              className="rounded-full border border-border/60 px-2.5 py-1 text-[11px] text-muted-foreground transition-colors hover:border-primary/40 hover:text-foreground disabled:opacity-50"
            >
              {s}
            </button>
          ))}
        </div>
      )}

      {/* 角色形象：欢迎态居中放大，会话中悬浮于输入框上方右侧，不随消息滚动 */}
      <div
        className={cn(
          'pointer-events-none absolute z-20 transition-all duration-500',
          msgs.length <= 1
            ? 'inset-x-0 top-0 bottom-24 flex flex-col items-center justify-center gap-2'
            : 'bottom-[72px] right-2',
        )}
      >
        <div className="relative">
          {/* DunDun 3D 数字人：GMTalker UE 导出的 glTF，按 avatar 状态切动画 clip */}
          <DunDun3D mood={avatar} size={msgs.length <= 1 ? 128 : 80} />
          <span
            className={cn(
              'absolute bottom-0.5 right-0.5 h-2.5 w-2.5 rounded-full border-2 border-background transition-colors',
              avatar === 'talk' ? 'animate-pulse bg-emerald-500' : avatar === 'wave' ? 'bg-sky-500' : 'bg-zinc-400',
            )}
          />
        </div>
        {msgs.length <= 1 && (
          <span className="text-[11px] text-muted-foreground/70">
            {role.name}
            {online ? '已就绪' : '未连接'}
          </span>
        )}
      </div>

      <div className="flex shrink-0 items-center gap-2 border-t border-border/50 py-3">
        <img
          src={role.avatarImg}
          alt={role.name}
          className="h-8 w-8 shrink-0 rounded-full object-cover ring-1 ring-black/5 dark:ring-white/10 scale-[1.12]"
        />
        <input
          value={input}
          maxLength={2000}
          onChange={(e) => setInput(e.target.value)}
          onKeyDown={(e) => {
            if (e.key === 'Enter' && !e.shiftKey) {
              e.preventDefault()
              send(input)
            }
          }}
          placeholder={role.placeholder}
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
  )
}
