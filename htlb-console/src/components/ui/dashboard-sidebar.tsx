import React, { useState } from 'react';
import {
  Search,
  ClipboardList,
  Calculator,
  Radar,
  BookOpen,
  Compass,
  Database,
  Library,
  MessagesSquare,
  Brain,
  Star,
  ScrollText,
  CalendarDays,
  Shapes,
  Sprout,
  Eye,
  LineChart,
  Bot,
  Newspaper,
  HardDriveDownload,
  Settings,
  ChevronDown,
  ChevronRight,
  PanelLeftClose,
  PanelLeftOpen,
  Command,
  X,
  Sparkles,
} from 'lucide-react';
import { IS_DIVINATION_SCOPE, DIVINATION_NAV_IDS } from '../../console-scope';

export type NavItemData = {
  id: string;
  title: string;
  icon: React.ElementType;
  badge?: number | string;
  shortcut?: string;
  children?: NavItemData[];
};

export type NavGroupData = {
  heading?: string;
  items: NavItemData[];
};

export type BrandData = {
  name: string;
  sub: string;
  workspaces?: string[];
};

// HTLB 主界面模块导航（默认数据，可被 props 覆盖）
//
// 分组依据不是「名词相近」，而是**这条链路的数据是怎么来的**——这是本项目的架构原则：
//   ① 检索  —— 答案来自已有语料，查得到才答得出
//   ② 测算  —— 答案由确定性算法算出来，全程不调用大模型，结果可复现
//   ③ 工具  —— 输入参数套规则计算（金额/时效），人工校验过的公式
//   ④ 智能体 —— 唯一会调 LLM 的一层，负责把上面三者的结果串成人话
// 按来源分组，用户才知道「这条结论能不能信、能不能复算」。
// 命名口径：写功能（人生指南 / 八字排盘），不写雅号（齐民要术）或口语（算卦）。
const allNavGroups: NavGroupData[] = [
  {
    items: [
      { id: 'home', title: '首页检索', icon: Search, shortcut: '⌘K' },
    ],
  },
  {
    // 股票分析：行情数据全部来自本地 Python 服务（tools/stock_server.py，5103）的
    // 实时爬取（腾讯/东财免费公开接口），按数据来源分层排列：
    // 爬取（自选股/爬库）→ 确定性测算（技术面/舆情标注）→ 智能体（AI 诊股）。
    heading: '股票分析',
    items: [
      { id: 'stock-watch', title: '自选股', icon: Eye },
      { id: 'stock-tech', title: '技术面研判', icon: LineChart },
      { id: 'stock-ai', title: 'AI 智能诊股', icon: Bot },
      { id: 'stock-news', title: '舆情速览', icon: Newspaper },
      { id: 'stock-data', title: '行情爬库', icon: HardDriveDownload },
    ],
  },
  {
    heading: '知识检索',
    items: [
      // 原「齐民要术」：页面内容是《高性价比人生指南》34 节逐节浏览，
      // 与北魏农书无关，属于雅号误作功能名，改回归属清晰的名称。
      { id: 'book', title: '人生指南', icon: BookOpen },
      { id: 'classics', title: '经典古籍', icon: Library },
      // 《齐民要术》全文（殆知阁 daizhigev20 开源数据集）：纯前端阅读与全文检索，不调后端
      { id: 'yaoshu', title: '齐民要术', icon: Sprout },
      // 后端已就绪（tools/rag_server.py + /api/htlb/rag/search），不再是占位
      { id: 'rag', title: 'RAG 检索', icon: Database },
    ],
  },
  {
    // 这几个模块的共同点：后端跑确定性算法，同一输入必得同一结果，不调大模型。
    heading: '确定性测算',
    items: [
      // 八字排盘是**纯确定性计算**：tools/bazi_server.py（5104）→ tianzhi-core，
      // 同一组输入必得同一盘，全程不调大模型；要断语请去 RAG 检索。
      { id: 'bazi', title: '八字排盘', icon: ScrollText },
      { id: 'wuxing', title: '五行人格', icon: Shapes },
      { id: 'qimen', title: '奇门排盘', icon: Compass },
      { id: 'personality', title: '人格测试', icon: Brain },
      { id: 'zodiac', title: '星座', icon: Star },
      // 数据已在库（G 模块 1095 天），走 /api/htlb/rag/days 区间查询，不再是占位
      { id: 'calendar', title: '日历通书', icon: CalendarDays },
    ],
  },
  {
    heading: '生活工具',
    items: [
      { id: 'decisions', title: '决策记录', icon: ClipboardList },
      { id: 'calculators', title: '算账', icon: Calculator },
      { id: 'radar', title: '时效雷达', icon: Radar },
    ],
  },
  {
    heading: '智能体',
    items: [
      { id: 'chat', title: '智能对话', icon: MessagesSquare },
      // 命理问事会调 LLM：确定性排盘 + 带出处检索都只是它的输入，模型负责串成人话，
      // 所以归智能体层而非测算层。原挂在「确定性测算」且名为「八字排盘」，属错标。
      { id: 'divination', title: '命理问事', icon: Sparkles },
    ],
  },
];

// 8080 精简构建（VITE_CONSOLE_SCOPE=divination）只保留排盘四件套；
// 完整构建原样输出，8088 的导航不受影响。
const navById: Record<string, NavItemData> = {};
for (const group of allNavGroups) {
  for (const item of group.items) navById[item.id] = item;
}

export const htlbNavGroups: NavGroupData[] = IS_DIVINATION_SCOPE
  ? [
      {
        heading: '排盘问事',
        items: DIVINATION_NAV_IDS.map((id) => navById[id]).filter(
          (item): item is NavItemData => Boolean(item),
        ),
      },
    ]
  : allNavGroups;

export const htlbBottomItems: NavItemData[] = IS_DIVINATION_SCOPE
  ? []
  : [{ id: 'settings', title: '设置', icon: Settings }];

export const defaultBrand: BrandData = {
  name: 'HTLB',
  sub: '高性价比人生指南',
  workspaces: ['个人工作台', '团队空间', '客户沙盘'],
};

function BrandSwitcher({
  brand = defaultBrand,
  selected,
  onSelect,
}: {
  brand?: BrandData;
  selected?: string;
  onSelect?: (ws: string) => void;
}) {
  const [isOpen, setIsOpen] = useState(false);
  const [internal, setInternal] = useState(brand.workspaces?.[0] ?? brand.name);

  const current = selected || internal;
  const handleSelect = onSelect || setInternal;

  return (
    <div className="relative">
      <div
        onClick={() => setIsOpen(!isOpen)}
        className="flex items-center justify-between px-2 py-2 mb-4 rounded-lg hover:bg-black/5 dark:hover:bg-white/5 cursor-pointer transition-colors select-none group"
      >
        <div className="flex items-center gap-3">
          <div className="w-8 h-8 rounded-[6px] bg-primary text-primary-foreground flex items-center justify-center font-semibold text-[13px] shadow-sm">
            {brand.name.charAt(0)}
          </div>
          <div className="flex flex-col overflow-hidden">
            <span className="text-[13px] font-medium leading-none mb-1 text-foreground truncate max-w-[120px]">
              {brand.name}
            </span>
            <span className="text-[11px] text-muted-foreground leading-none">{brand.sub}</span>
          </div>
        </div>
        <ChevronDown className="w-4 h-4 text-muted-foreground/50 group-hover:text-foreground/70 transition-colors shrink-0" strokeWidth={1.5} />
      </div>

      {isOpen && (
        <>
          <div className="fixed inset-0 z-40" onClick={() => setIsOpen(false)} />
          <div className="absolute top-[52px] left-0 w-full bg-card border border-border/50 rounded-lg shadow-xl z-50 py-1 flex flex-col gap-0.5 animate-in fade-in zoom-in-95 duration-100">
            {(brand.workspaces ?? []).map((ws) => (
              <div
                key={ws}
                onClick={() => {
                  handleSelect(ws);
                  setIsOpen(false);
                }}
                className={`px-3 py-2 mx-1 text-[13px] rounded-md cursor-pointer transition-colors ${
                  current === ws
                    ? 'bg-primary/10 text-primary font-medium'
                    : 'text-foreground/80 hover:bg-black/5 dark:hover:bg-white/5'
                }`}
              >
                {ws}
              </div>
            ))}
            <div className="h-px bg-border/50 my-1 mx-2" />
            <div className="px-3 py-2 mx-1 text-[13px] text-muted-foreground hover:bg-black/5 dark:hover:bg-white/5 rounded-md cursor-pointer flex items-center gap-2 transition-colors">
              <span className="text-[16px] leading-none mb-0.5">+</span> 新建工作台
            </div>
          </div>
        </>
      )}
    </div>
  );
}

function NavItem({
  item,
  activeId,
  onSelect,
  level = 0,
}: {
  item: NavItemData;
  activeId: string;
  onSelect: (id: string) => void;
  level?: number;
}) {
  const isActive = activeId === item.id;
  const hasChildren = !!item.children;
  const [isOpen, setIsOpen] = useState(false);

  const handleClick = () => {
    if (hasChildren) {
      setIsOpen(!isOpen);
    } else {
      onSelect(item.id);
    }
  };

  return (
    <div className="flex flex-col w-full">
      <div
        className={`group flex items-center justify-between px-2.5 py-[7px] max-lg:py-2.5 rounded-[6px] cursor-pointer transition-all duration-200 select-none
          ${
            isActive
              ? 'bg-primary/10 text-foreground font-medium'
              : 'text-muted-foreground hover:bg-black/5 dark:hover:bg-white/5 hover:text-foreground/90'
          }
        `}
        style={{ paddingLeft: `${level * 12 + 10}px` }}
        onClick={handleClick}
      >
        <div className="flex items-center gap-2.5">
          <item.icon
            className={`w-[16px] h-[16px] transition-colors
              ${isActive ? 'text-primary' : 'text-muted-foreground/70 group-hover:text-foreground/70'}
            `}
            strokeWidth={1.5}
          />
          <span className="text-[13px] tracking-wide truncate">{item.title}</span>
        </div>

        <div className="flex items-center gap-2">
          {item.shortcut && (
            <kbd className="hidden group-hover:inline-flex items-center justify-center h-5 px-1.5 text-[10px] font-medium font-mono text-muted-foreground/60 bg-background/50 border border-border/50 rounded-[4px] shadow-xs">
              {item.shortcut}
            </kbd>
          )}
          {item.badge !== undefined && item.badge !== '' && (
            <span className="flex items-center justify-center min-w-[20px] h-5 px-1.5 text-[10px] font-medium rounded-full bg-primary/10 text-primary">
              {item.badge}
            </span>
          )}
          {hasChildren && (
            <ChevronRight
              className={`w-3.5 h-3.5 text-muted-foreground/50 transition-transform duration-200 ${isOpen ? 'rotate-90' : ''}`}
              strokeWidth={2}
            />
          )}
        </div>
      </div>

      {hasChildren && (
        <div
          className={`grid transition-[grid-template-rows,opacity] duration-300 ease-in-out ${
            isOpen ? 'grid-rows-[1fr] opacity-100' : 'grid-rows-[0fr] opacity-0'
          }`}
        >
          <div className="overflow-hidden min-h-0 relative flex flex-col gap-0.5 mt-0.5">
            <div
              className="absolute top-0 bottom-0 border-l border-black/5 dark:border-white/5"
              style={{ left: `${level * 12 + 17.5}px` }}
            />
            {item.children!.map((child) => (
              <NavItem
                key={child.id}
                item={child}
                activeId={activeId}
                onSelect={onSelect}
                level={level + 1}
              />
            ))}
          </div>
        </div>
      )}
    </div>
  );
}

export function SidebarNav({
  className = '',
  activeId,
  onSelect,
  navGroups = htlbNavGroups,
  bottomItems = htlbBottomItems,
  brand = defaultBrand,
  activeWorkspace,
  onWorkspaceSelect,
}: {
  className?: string;
  activeId?: string;
  onSelect?: (id: string) => void;
  navGroups?: NavGroupData[];
  bottomItems?: NavItemData[];
  brand?: BrandData;
  activeWorkspace?: string;
  onWorkspaceSelect?: (ws: string) => void;
}) {
  const [internalId, setInternalId] = useState('home');
  const currentId = activeId !== undefined ? activeId : internalId;
  const handleSelect = onSelect || setInternalId;

  return (
    <div
      className={`flex flex-col w-[260px] h-full bg-card/50 border-r border-border/50 p-3 font-sans ${className}`}
    >
      <BrandSwitcher brand={brand} selected={activeWorkspace} onSelect={onWorkspaceSelect} />

      <div className="flex-1 overflow-y-auto [&::-webkit-scrollbar]:hidden [-ms-overflow-style:none] [scrollbar-width:none] flex flex-col gap-4 mt-2">
        {navGroups.map((group, idx) => (
          <div key={idx} className="flex flex-col gap-0.5">
            {group.heading && (
              <span className="px-2.5 mb-1 text-[11px] font-semibold tracking-wider text-muted-foreground/50 uppercase">
                {group.heading}
              </span>
            )}
            {group.items.map((item) => (
              <NavItem
                key={item.id}
                item={item}
                activeId={currentId}
                onSelect={handleSelect}
              />
            ))}
          </div>
        ))}
      </div>

      <div className="mt-auto pt-4 border-t border-border/50 flex flex-col gap-0.5">
        {bottomItems.map((item) => (
          <NavItem key={item.id} item={item} activeId={currentId} onSelect={handleSelect} />
        ))}
      </div>
    </div>
  );
}

// 扁平化默认导航，供布局层做标题查找
const flatten = (items: NavItemData[]): NavItemData[] =>
  items.reduce((acc, item) => {
    acc.push(item);
    if (item.children) acc.push(...flatten(item.children));
    return acc;
  }, [] as NavItemData[]);

export const flatHtlbNav: NavItemData[] = flatten([
  ...htlbNavGroups.flatMap((g) => g.items),
  ...htlbBottomItems,
]);

// ⌘K 命令面板（纯 UI，由布局层控制开合）
export function CommandPalette({
  open,
  onClose,
  onSubmit,
}: {
  open: boolean;
  onClose: () => void;
  onSubmit: (q: string) => void;
}) {
  const [value, setValue] = useState('');
  if (!open) return null;

  const submit = () => {
    onSubmit(value.trim());
    setValue('');
  };

  return (
    <div className="fixed inset-0 z-50 flex items-start justify-center pt-[15vh] bg-background/40 backdrop-blur-sm px-4">
      <div className="absolute inset-0" onClick={onClose} />
      <div className="relative w-full max-w-xl bg-card border border-border/50 rounded-xl shadow-2xl overflow-hidden animate-in fade-in zoom-in-95 duration-200">
        <div className="flex items-center px-4 border-b border-border/50">
          <Search className="w-[18px] h-[18px] text-muted-foreground/70 mr-3 shrink-0" strokeWidth={1.5} />
          <input
            autoFocus
            value={value}
            onChange={(e) => setValue(e.target.value)}
            onKeyDown={(e) => {
              if (e.key === 'Enter') submit();
              if (e.key === 'Escape') onClose();
            }}
            className="flex-1 bg-transparent py-4 outline-none text-[14px] text-foreground placeholder:text-muted-foreground/50"
            placeholder="搜索条目：被裁了 / 安全带 / 押金 / 喝酒…"
          />
          <kbd
            onClick={onClose}
            className="hidden sm:inline-flex items-center justify-center h-5 px-1.5 ml-2 text-[10px] font-medium font-mono text-muted-foreground/70 bg-black/5 dark:bg-white/10 border border-black/10 dark:border-white/10 rounded-[4px] cursor-pointer hover:text-foreground hover:bg-black/10 dark:hover:bg-white/20 transition-colors"
          >
            ESC
          </kbd>
          <button
            onClick={onClose}
            className="ml-3 p-1 rounded-md text-muted-foreground/70 hover:bg-black/5 dark:hover:bg-white/10 hover:text-foreground transition-colors"
          >
            <X className="w-[18px] h-[18px]" strokeWidth={1.5} />
          </button>
        </div>
        <div className="p-2 py-8 flex flex-col items-center justify-center">
          <Command className="w-6 h-6 text-muted-foreground/30 mb-2" strokeWidth={1.5} />
          <p className="text-[13px] text-muted-foreground font-medium">输入关键词检索 765 条带证据等级的生活建议</p>
        </div>
      </div>
    </div>
  );
}

export { PanelLeftClose as SidebarCloseIcon, PanelLeftOpen as SidebarOpenIcon };
