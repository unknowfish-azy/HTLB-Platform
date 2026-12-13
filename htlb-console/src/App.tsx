import { useEffect, useState } from 'react'
import { useLocation, useNavigate, Outlet } from 'react-router-dom'
import {
  SidebarNav,
  CommandPalette,
  flatHtlbNav,
  SidebarCloseIcon,
  SidebarOpenIcon,
  defaultBrand,
} from './components/ui/dashboard-sidebar'
import { MessageDock } from './components/ui/message-dock'
import { CHAT_ROLES, DOCK_CHARACTERS, useChatRole } from './context/ChatRoleContext'
import AgentFab from './components/agent-fab'
import HanYaoFuBg from './components/HanYaoFuBg'
import { IS_DIVINATION_SCOPE } from './console-scope'

// 路由 path → 侧栏导航 id（用于高亮与面包屑）
function routeToNavId(pathname: string): string {
  if (pathname.startsWith('/stock/watch')) return 'stock-watch'
  if (pathname.startsWith('/stock/tech')) return 'stock-tech'
  if (pathname.startsWith('/stock/ai')) return 'stock-ai'
  if (pathname.startsWith('/stock/news')) return 'stock-news'
  if (pathname.startsWith('/stock/agent')) return 'stock-agent'
  if (pathname.startsWith('/stock/data')) return 'stock-data'
  if (pathname.startsWith('/decisions')) return 'decisions'
  if (pathname.startsWith('/calc')) return 'calculators'
  if (pathname.startsWith('/radar')) return 'radar'
  if (pathname.startsWith('/qimen')) return 'qimen'
  if (pathname.startsWith('/wuxing')) return 'wuxing'
  if (pathname.startsWith('/chat')) return 'chat'
  if (pathname.startsWith('/book')) return 'book'
  if (pathname.startsWith('/yaoshu')) return 'yaoshu'
  if (pathname.startsWith('/classics')) return 'classics'
  if (pathname.startsWith('/rag')) return 'rag'
  if (pathname.startsWith('/personality')) return 'personality'
  if (pathname.startsWith('/divination')) return 'divination'
  if (pathname.startsWith('/bazi')) return 'bazi'
  if (pathname.startsWith('/zodiac')) return 'zodiac'
  if (pathname.startsWith('/calendar')) return 'calendar'
  return 'home'
}

export default function AppLayout() {
  const location = useLocation()
  const navigate = useNavigate()
  const { setRole, setPending } = useChatRole()
  const [isOpen, setIsOpen] = useState(
    () => typeof window === 'undefined' || window.innerWidth >= 1024,
  )
  const [paletteOpen, setPaletteOpen] = useState(false)

  // 手机端：切路由后自动收起抽屉，避免遮住内容
  useEffect(() => {
    if (window.innerWidth < 1024) setIsOpen(false)
  }, [location.pathname])

  const activeId = routeToNavId(location.pathname)
  const activeItem = flatHtlbNav.find((i) => i.id === activeId)
  const title = activeItem ? activeItem.title : 'HTLB'

  const handleSelect = (id: string) => {
    const map: Record<string, string> = {
      home: '/',
      'stock-watch': '/stock/watch',
      'stock-tech': '/stock/tech',
      'stock-ai': '/stock/ai',
      'stock-news': '/stock/news',
      'stock-data': '/stock/data',
      'stock-agent': '/stock/agent',
      decisions: '/decisions',
      calculators: '/calc',
      radar: '/radar',
      qimen: '/qimen',
      wuxing: '/wuxing',
      chat: '/chat',
      book: '/book',
      yaoshu: '/yaoshu',
      classics: '/classics',
      rag: '/rag',
      personality: '/personality',
      divination: '/divination',
      bazi: '/bazi',
      zodiac: '/zodiac',
      calendar: '/calendar',
    }
    if (map[id]) {
      navigate(map[id])
      return
    }
    if (id === 'settings') {
      // 设置暂无独立页面，回首页占位
      return
    }
  }

  // ⌘K / Ctrl+K 打开命令面板
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === 'k') {
        e.preventDefault()
        setPaletteOpen(true)
      }
    }
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [])

  return (
    <div className="flex h-dvh w-full bg-background text-foreground overflow-hidden">
      {/* 手机端侧栏抽屉遮罩：点空白处收起；桌面端始终是常驻栏 */}
      {isOpen && (
        <div
          className="fixed inset-0 z-30 bg-black/40 md:hidden"
          onClick={() => setIsOpen(false)}
          aria-hidden="true"
        />
      )}
      <div
        className={`h-full shrink-0 overflow-hidden bg-card/50 border-r border-border/50 transition-all duration-300 ease-in-out
          fixed inset-y-0 left-0 z-40 w-[260px] md:static md:inset-auto md:z-auto ${
          isOpen
            ? 'translate-x-0 md:w-[260px] md:opacity-100'
            : '-translate-x-full md:translate-x-0 md:w-0 md:opacity-0 md:border-none'
        }`}
      >
        <SidebarNav
          className="w-[260px] border-none bg-transparent"
          activeId={activeId}
          onSelect={handleSelect}
        />
      </div>

      <div className="flex-1 flex flex-col min-w-0">
        <header className="relative h-14 border-b border-border/50 flex items-center px-3 md:px-4 justify-between bg-card shrink-0">
          <div className="flex items-center gap-3">
            <button
              onClick={() => setIsOpen(!isOpen)}
              className="p-1.5 rounded-md text-muted-foreground hover:bg-black/5 dark:hover:bg-white/5 hover:text-foreground transition-colors"
              aria-label="切换侧栏"
            >
              {isOpen ? (
                <SidebarCloseIcon className="w-[18px] h-[18px]" strokeWidth={1.5} />
              ) : (
                <SidebarOpenIcon className="w-[18px] h-[18px]" strokeWidth={1.5} />
              )}
            </button>
            <div className="flex items-center gap-2 text-sm text-muted-foreground">
              <span className="truncate">{defaultBrand.name}</span>
              <span>/</span>
              <span className="font-medium text-foreground truncate">{title}</span>
            </div>
          </div>

          {/* 头部聊天角色切换 dock：绝对定位居中，不参与 flex 布局；精简构建无对话页，隐藏 */}
          {!IS_DIVINATION_SCOPE && (
          <div className="pointer-events-none absolute left-1/2 top-1/2 z-30 -translate-x-1/2 -translate-y-1/2 scale-[0.9]">
            <div className="pointer-events-auto">
              <MessageDock
                characters={DOCK_CHARACTERS}
                position="inline"
                expandedWidth={440}
                theme="light"
                placeholder={(name) => `对 ${name} 说…`}
                onCharacterSelect={(c) => {
                  const r = CHAT_ROLES.find((x) => x.name === c.name)
                  if (r) setRole(r)
                }}
                onMessageSend={(text, c) => {
                  const r = CHAT_ROLES.find((x) => x.name === c.name)
                  if (r) setRole(r)
                  setPending(text)
                  navigate('/chat')
                }}
              />
            </div>
          </div>
          )}

          <div className="flex items-center gap-3">
            {!IS_DIVINATION_SCOPE && (
            <button
              onClick={() => setPaletteOpen(true)}
              className="hidden md:flex items-center gap-2 h-8 w-64 px-2.5 rounded-md bg-black/5 dark:bg-white/5 text-[12px] text-muted-foreground hover:text-foreground transition-colors"
            >
              <span>搜索条目…</span>
              <kbd className="ml-auto inline-flex items-center justify-center h-5 px-1.5 text-[10px] font-mono bg-background/50 border border-border/50 rounded-[4px]">
                ⌘K
              </kbd>
            </button>
            )}
            <div className="w-8 h-8 bg-primary/10 rounded-full border border-primary/20 flex items-center justify-center text-[12px] font-semibold text-primary">
              {defaultBrand.name.charAt(0)}
            </div>
          </div>
        </header>

        <main className="flex-1 overflow-y-auto overflow-x-hidden pb-[env(safe-area-inset-bottom)] [&::-webkit-scrollbar]:hidden [-ms-overflow-style:none] [scrollbar-width:none]">
          <HanYaoFuBg />
          <Outlet />
        </main>
      </div>

      {!IS_DIVINATION_SCOPE && (
        <CommandPalette
          open={paletteOpen}
          onClose={() => setPaletteOpen(false)}
          onSubmit={(q) => {
            setPaletteOpen(false)
            navigate(q ? `/?q=${encodeURIComponent(q)}` : '/')
          }}
        />
      )}

      {!IS_DIVINATION_SCOPE && <AgentFab />}
    </div>
  )
}
