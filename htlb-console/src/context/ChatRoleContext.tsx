import { createContext, useContext, useState, type ReactNode } from 'react'

/**
 * 智能体角色（聊天角色切换）
 *
 * 头部 MessageDock 选择角色 → 全局 role 切换 → /chat 页按角色分线程对话。
 * 后端 /api/htlb/mini/chat 是同一个智能体；角色名会作为检索路由的先验
 * （奇门师傅优先 E、决策参谋优先 A），但不改变「算的归算，检索归检索」的边界。
 */

export type ChatRole = {
  id: string
  emoji: string
  name: string
  online: boolean
  backgroundColor?: string
  gradientColors?: string
  /** 角色专属形象立绘（public/characters/，Q 版 3D 盲盒风，贴近各自功能） */
  avatarImg: string
  greeting: string
  placeholder: string
  suggestions: string[]
}

export const CHAT_ROLES: ChatRole[] = [
  {
    id: 'advisor',
    emoji: '🧭',
    name: '决策参谋',
    online: true,
    backgroundColor: 'bg-emerald-300',
    gradientColors: '#6ee7b7, #d1fae5',
    avatarImg: '/characters/advisor.jpg',
    greeting:
      '我是决策参谋。把「该不该做」的问题交给我——我会检索 799 条带证据等级的建议，并给出可回查的出处。',
    placeholder: '问一个「该不该做」的问题…',
    suggestions: ['今年适合换工作吗', '被裁了怎么办', '要不要花 3000 元报私教课'],
  },
  {
    id: 'calc',
    emoji: '🧮',
    name: '算账先生',
    online: true,
    backgroundColor: 'bg-amber-300',
    gradientColors: '#fcd34d, #fef3c7',
    avatarImg: '/characters/calc.jpg',
    greeting: '我是算账先生。补偿金、伤残补助、押金违约金——把数字报给我，我按规则口径算给你看。',
    placeholder: '要算哪笔账？',
    suggestions: ['N+1 能拿多少', '押金不退怎么算', '十级伤残赔几个月工资'],
  },
  {
    id: 'radar',
    emoji: '📡',
    name: '雷达员',
    online: true,
    backgroundColor: 'bg-sky-300',
    gradientColors: '#7dd3fc, #e0f2fe',
    avatarImg: '/characters/radar.jpg',
    greeting: '我是雷达员。盯政策文件的修订与过期——问我哪些来源最近变了、变得对哪些建议有影响。',
    placeholder: '问来源与变更…',
    suggestions: ['最近哪些来源变了', '刑法最近有修订吗', '雷达都盯哪些网站'],
  },
  {
    id: 'qimen',
    emoji: '🌙',
    name: '奇门师傅',
    online: true,
    backgroundColor: 'bg-violet-300',
    gradientColors: '#c4b5fd, #ede9fe',
    avatarImg: '/characters/qimen.jpg',
    greeting:
      '我是奇门师傅。排盘是确定性算法（时家/日家/月家/年家 → 遁局 → 九宫），盘面照排，解释只从奇门语料里取。',
    placeholder: '报个时间来排盘…',
    suggestions: ['现在是什么局', '值符值使是什么', '今天下午三点排一盘'],
  },
]

/**
 * MessageDock 的角色列表：组件内部 slice(1, -1) 只渲染中间的角色按钮，
 * 首尾两个是装饰位（左侧 ✨ 品牌位、右侧菜单/发送切换位）。
 */
export const DOCK_CHARACTERS = [
  { emoji: '✨', name: 'HTLB', online: true },
  // dock 组件的图片字段叫 avatar，从角色立绘映射过来（无图时回退 emoji）
  ...CHAT_ROLES.map((r) => ({ ...r, avatar: r.avatarImg })),
  { emoji: '🤖', name: 'Menu', online: false },
]

type ChatRoleContextValue = {
  role: ChatRole
  setRole: (r: ChatRole) => void
  /** 头部 dock 发出的快速消息，由 /chat 页取走并发送 */
  pending: string | null
  setPending: (m: string | null) => void
}

const ChatRoleContext = createContext<ChatRoleContextValue | null>(null)

export function ChatRoleProvider({ children }: { children: ReactNode }) {
  const [role, setRole] = useState<ChatRole>(CHAT_ROLES[0])
  const [pending, setPending] = useState<string | null>(null)
  return (
    <ChatRoleContext.Provider value={{ role, setRole, pending, setPending }}>
      {children}
    </ChatRoleContext.Provider>
  )
}

export function useChatRole() {
  const ctx = useContext(ChatRoleContext)
  if (!ctx) throw new Error('useChatRole 必须在 ChatRoleProvider 内使用')
  return ctx
}
