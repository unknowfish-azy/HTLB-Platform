#!/usr/bin/env node
/**
 * 角色-菜单一致性自检（零依赖，node scripts/check-role-sync.mjs）
 *
 * 规则：左侧主菜单新增功能后，智能对话必须同步补充对应角色。
 * 这里不做「自动生成角色」（各角色的话术/立绘无法自动推导），而是把
 * 「漏配」变成构建期可见的显式失败：
 *   1. 每个 ChatRole.navId 必须能在 dashboard-sidebar 里找到；
 *   2. 菜单项必须被某个角色覆盖，或显式登记进 EXEMPT（并写清理由）。
 * 新增菜单项若既不配角色也不进豁免表，脚本会报错并退出码 1。
 */
import { readFileSync } from 'node:fs'
import { dirname, join } from 'node:path'
import { fileURLToPath } from 'node:url'

const ROOT = join(dirname(fileURLToPath(import.meta.url)), '..')
const SIDEBAR = join(ROOT, 'src/components/ui/dashboard-sidebar.tsx')
const ROLES = join(ROOT, 'src/context/ChatRoleContext.tsx')

/** 不配专属角色也合理：纯工具页、聚合入口、系统菜单（理由写在这里，便于以后复查） */
const EXEMPT = {
  home: '首页检索是全局入口，不是功能域',
  'stock-watch': '自选股/技术面/舆情/爬库是数据来源层级，统一由「股票分析师」覆盖',
  'stock-tech': '同上，数据来源层级',
  'stock-news': '同上，数据来源层级',
  'stock-agent': '同上，选股结果已注入股票分析师的行情快照',
  'stock-data': '同上，爬库是运维页',
  book: '人生指南与「决策参谋」同源（A 模块），无需重复角色',
  yaoshu: '纯前端阅读页，无独立语料通道',
  rag: '通用检索入口，各角色已内置各自模块',
  personality: '人格测试语料量小，暂未单列角色',
  calendar: '黄历由八字/卦师按需检索 G 模块',
  chat: '智能对话本身不是功能域',
  settings: '系统菜单',
  logout: '系统菜单',
}

const read = (p) => readFileSync(p, 'utf8')

const navIds = [...read(SIDEBAR).matchAll(/\{\s*id:\s*'([\w-]+)',\s*title:/g)].map((m) => m[1])
const roles = [...read(ROLES).matchAll(/\{\s*id:\s*'([\w-]+)',\s*navId:\s*'([\w-]+)',/g)].map(
  (m) => ({ id: m[1], navId: m[2] }),
)

const errors = []
const navSet = new Set(navIds)
const covered = new Set(roles.map((r) => r.navId))

if (!navIds.length) errors.push('未从 dashboard-sidebar.tsx 解析到任何菜单项（正则可能失效）')
if (!roles.length) errors.push('未从 ChatRoleContext.tsx 解析到任何角色（正则可能失效）')

for (const r of roles) {
  if (!navSet.has(r.navId)) {
    errors.push(`角色「${r.id}」指向的菜单 ${r.navId} 不存在（菜单被改名/删除？）`)
  }
}

const byNav = new Map()
for (const r of roles) {
  const arr = byNav.get(r.navId) || []
  arr.push(r.id)
  byNav.set(r.navId, arr)
}
for (const [navId, ids] of byNav) {
  if (ids.length > 1) errors.push(`菜单 ${navId} 被多个角色重复占用：${ids.join(', ')}`)
}

for (const navId of navIds) {
  if (!covered.has(navId) && !(navId in EXEMPT)) {
    errors.push(`菜单「${navId}」既没有对应角色，也未登记豁免——请在 CHAT_ROLES 里补角色，或加入 EXEMPT`)
  }
}
for (const navId of Object.keys(EXEMPT)) {
  if (!navSet.has(navId)) errors.push(`EXEMPT 里的 ${navId} 已不在菜单中，应清掉`)
}

if (errors.length) {
  console.error(`角色-菜单自检失败（${errors.length} 项）：`)
  for (const e of errors) console.error('  - ' + e)
  process.exit(1)
}
console.log(`角色-菜单自检通过：菜单 ${navIds.length} 项，角色 ${roles.length} 个，豁免 ${Object.keys(EXEMPT).length} 项`)
