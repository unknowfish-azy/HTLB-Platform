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
  /**
   * 对应的左侧主菜单 id（dashboard-sidebar.tsx）。
   * 用来保证「菜单加了功能 → 智能对话有对应角色」：scripts/check-role-sync.mjs
   * 会校验这里的每个值都能在菜单里找到，菜单新增项则必须显式登记（配角色或进豁免表）。
   */
  navId: string
  emoji: string
  name: string
  online: boolean
  backgroundColor?: string
  gradientColors?: string
  /** 角色专属形象立绘（public/characters/，Q 版 3D 盲盒风，贴近各自功能） */
  avatarImg: string
  /** 全身 3D 数字人立绘（public/characters3d/，由视觉模型从 avatarImg 重绘，聊天区展示用） */
  avatar3d: string
  greeting: string
  placeholder: string
  suggestions: string[]
}

export const CHAT_ROLES: ChatRole[] = [
  {
    id: 'advisor',
    navId: 'decisions',
    emoji: '🧭',
    name: '决策参谋',
    online: true,
    backgroundColor: 'bg-emerald-300',
    gradientColors: '#6ee7b7, #d1fae5',
    avatarImg: '/characters/advisor.jpg',
    avatar3d: '/characters3d/advisor.jpg',
    greeting:
      '我是决策参谋。把「该不该做」的问题交给我——我会检索 799 条带证据等级的建议，并给出可回查的出处。',
    placeholder: '问一个「该不该做」的问题…',
    suggestions: ['今年适合换工作吗', '被裁了怎么办', '要不要花 3000 元报私教课'],
  },
  {
    id: 'calc',
    navId: 'calculators',
    emoji: '🧮',
    name: '算账先生',
    online: true,
    backgroundColor: 'bg-amber-300',
    gradientColors: '#fcd34d, #fef3c7',
    avatarImg: '/characters/calc.jpg',
    avatar3d: '/characters3d/calc.jpg',
    greeting: '我是算账先生。补偿金、伤残补助、押金违约金——把数字报给我，我按规则口径算给你看。',
    placeholder: '要算哪笔账？',
    suggestions: ['N+1 能拿多少', '押金不退怎么算', '十级伤残赔几个月工资'],
  },
  {
    id: 'radar',
    navId: 'radar',
    emoji: '📡',
    name: '雷达员',
    online: true,
    backgroundColor: 'bg-sky-300',
    gradientColors: '#7dd3fc, #e0f2fe',
    avatarImg: '/characters/radar.jpg',
    avatar3d: '/characters3d/radar.jpg',
    greeting: '我是雷达员。盯政策文件的修订与过期——问我哪些来源最近变了、变得对哪些建议有影响。',
    placeholder: '问来源与变更…',
    suggestions: ['最近哪些来源变了', '刑法最近有修订吗', '雷达都盯哪些网站'],
  },
  {
    id: 'qimen',
    navId: 'qimen',
    emoji: '🌙',
    name: '奇门师傅',
    online: true,
    backgroundColor: 'bg-violet-300',
    gradientColors: '#c4b5fd, #ede9fe',
    avatarImg: '/characters/qimen.jpg',
    avatar3d: '/characters3d/qimen.jpg',
    greeting:
      '我是奇门师傅。排盘是确定性算法（时家/日家/月家/年家 → 遁局 → 九宫），盘面照排，解释只从奇门语料里取。',
    placeholder: '报个时间来排盘…',
    suggestions: ['现在是什么局', '值符值使是什么', '今天下午三点排一盘'],
  },
  // —— 以下 6 个角色与左侧主菜单的功能域一一对应，检索各自页面的同一套数据源 ——
  {
    id: 'stock',
    navId: 'stock-ai',
    emoji: '📈',
    name: '股票分析师',
    online: true,
    backgroundColor: 'bg-rose-300',
    gradientColors: '#fda4af, #ffe4e6',
    avatarImg: '/characters3d/stock.jpg',
    avatar3d: '/characters3d/stock.jpg',
    greeting:
      '我是股票分析师。报股票代码或名称给我——行情、技术指标、选股 Agent 结果都是程序实时抓的，我负责讲明白。仅供参考，不构成投资建议。',
    placeholder: '报代码或名称，如 600519 / 茅台…',
    suggestions: ['600519 现在行情怎么样', '茅台和五粮液哪个好', '选股 Agent 今天选了什么'],
  },
  {
    id: 'bazi',
    navId: 'bazi',
    emoji: '📜',
    name: '八字师傅',
    online: true,
    backgroundColor: 'bg-orange-300',
    gradientColors: '#fdba74, #ffedd5',
    avatarImg: '/characters3d/bazi.jpg',
    avatar3d: '/characters3d/bazi.jpg',
    greeting:
      '我是八字师傅。把出生年月日时（最好精确到分钟）和性别报给我——排盘是程序算的，四柱、十神、喜用神一目了然。',
    placeholder: '报出生时间，如 1990-05-15 14:30…',
    suggestions: ['1990年5月15日14点30分，男，看看命局', '我的喜用神是什么', '今年流年运势如何'],
  },
  {
    id: 'wuxing',
    navId: 'wuxing',
    emoji: '☯️',
    name: '五行先生',
    online: true,
    backgroundColor: 'bg-teal-300',
    gradientColors: '#5eead4, #ccfbf1',
    avatarImg: '/characters3d/wuxing.jpg',
    avatar3d: '/characters3d/wuxing.jpg',
    greeting:
      '我是五行先生。从你的日主五行看性格禀赋——金木水火土，缺什么、喜什么、对应哪颗主星，说给你听。',
    placeholder: '先报出生时间，再聊五行…',
    suggestions: ['我的五行属什么', '五行缺什么怎么看', '我的性格对应哪颗星'],
  },
  {
    id: 'guji',
    navId: 'classics',
    emoji: '📚',
    name: '古籍先生',
    online: true,
    backgroundColor: 'bg-stone-300',
    gradientColors: '#d6d3d1, #f5f5f4',
    avatarImg: '/characters3d/guji.jpg',
    avatar3d: '/characters3d/guji.jpg',
    greeting:
      '我是古籍先生。易经、道德经、孙子兵法、战国策——引原文、讲出处，用老祖宗的话解今天的局。',
    placeholder: '问一句经典，或说说你的处境…',
    suggestions: ['「上善若水」怎么理解', '乾卦的六爻都讲了什么', '知己知彼出自哪一篇'],
  },
  {
    id: 'gua',
    navId: 'divination',
    emoji: '🎴',
    name: '卦师',
    online: true,
    backgroundColor: 'bg-indigo-300',
    gradientColors: '#a5b4fc, #e0e7ff',
    avatarImg: '/characters3d/gua.jpg',
    avatar3d: '/characters3d/gua.jpg',
    greeting:
      '我是卦师。报一件事，我按当前时辰起局——先定用神，再看星门神的生克，断一个倾向给你参考。',
    placeholder: '说一件想问的事…',
    suggestions: ['算一卦：今年适合换工作吗', '问个财运', '这事能不能成'],
  },
  {
    id: 'astro',
    navId: 'zodiac',
    emoji: '⭐',
    name: '星座师',
    online: true,
    backgroundColor: 'bg-fuchsia-300',
    gradientColors: '#f0abfc, #fae8ff',
    avatarImg: '/characters3d/astro.jpg',
    avatar3d: '/characters3d/astro.jpg',
    greeting:
      '我是星座师。十二星座、四象、守护星、水逆——星象怎么说我就怎么讲，语料里没有的不编。',
    placeholder: '问星座，如「双鱼座财运」…',
    suggestions: ['双鱼座的性格特点', '狮子座和什么座最配', '水逆期要注意什么'],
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
