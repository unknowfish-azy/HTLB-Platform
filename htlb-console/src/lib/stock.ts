// 股票分析共享工具：代码规整、自选股本地存储、类型定义
// 行情数据链路：前端 → 后端 /api/htlb/stock/**（薄代理）→ 本地 Python stock_server(5103) → 腾讯/东财免费接口

export type Quote = {
  code: string
  name?: string
  price?: number
  prev_close?: number
  open?: number
  high?: number
  low?: number
  change?: number
  change_pct?: number
  turnover_pct?: number
  pe_ttm?: number
  pb?: number
  float_mv_yi?: number
  total_mv_yi?: number
  amount_wan?: number
  time?: string
  volume_hand?: string
  error?: string
}

export type KRow = {
  date: string
  open: number
  close: number
  high: number
  low: number
  volume: number
}

export type Indicator = {
  last_date: string
  close: number
  ma: { ma5: number | null; ma10: number | null; ma20: number | null; ma60: number | null }
  macd: { dif: number | null; dea: number | null; hist: number | null }
  rsi: { rsi14: number | null }
  kdj: { k: number | null; d: number | null; j: number | null }
  boll: { mid: number | null; up: number | null; low: number | null }
  signals: Array<{ name: string; state: string; note: string }>
}

export type NewsItem = {
  title: string
  url: string
  source: string
  date: string
  sentiment: number
}

/** '600519' / 'sh600519' / 'SZ000001' → 'sh600519'；北交所暂不支持 */
export function normalizeStockCode(input: string): string | null {
  const s = (input || '').trim().toLowerCase()
  const m = s.match(/^(sh|sz|bj)?(\d{6})$/)
  if (!m) return null
  const p = m[1]
  const num = m[2]
  if (p === 'bj') return null
  if (p) return p + num
  if (num.startsWith('6') || num.startsWith('9') || num.startsWith('5')) return 'sh' + num
  return 'sz' + num
}

// ------------------------------------------------ 自选股（localStorage 持久化，与聊天线程同模式）
const WATCH_KEY = 'htlb_stock_watch_v1'

export type WatchItem = { code: string; name: string }

export function loadWatch(): WatchItem[] {
  try {
    const raw = localStorage.getItem(WATCH_KEY)
    const arr = raw ? JSON.parse(raw) : []
    return Array.isArray(arr) ? arr.filter((x) => x && typeof x.code === 'string') : []
  } catch {
    return []
  }
}

export function saveWatch(items: WatchItem[]) {
  localStorage.setItem(WATCH_KEY, JSON.stringify(items.slice(0, 50)))
}

/** 常用快捷股（方便起手，不构成推荐） */
export const QUICK_PICKS: WatchItem[] = [
  { code: 'sh600519', name: '贵州茅台' },
  { code: 'sz300750', name: '宁德时代' },
  { code: 'sz002594', name: '比亚迪' },
  { code: 'sh688981', name: '中芯国际' },
  { code: 'sh600036', name: '招商银行' },
  { code: 'sz300059', name: '东方财富' },
]

/** 涨跌配色：A 股口径红涨绿跌 */
export function pctColor(v?: number): string {
  if (v === undefined || v === null || Number.isNaN(v)) return 'text-muted-foreground'
  if (v > 0) return 'text-red-600 dark:text-red-400'
  if (v < 0) return 'text-emerald-600 dark:text-emerald-400'
  return 'text-muted-foreground'
}

export function fmtPct(v?: number): string {
  if (v === undefined || v === null || Number.isNaN(v)) return '--'
  const s = v > 0 ? '+' : ''
  return `${s}${v.toFixed(2)}%`
}
