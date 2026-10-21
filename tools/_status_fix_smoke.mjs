/**
 * 验证 status 修复：八字 / 五行 / RAG 三页是否真的识别到在线并自动起算。
 *
 * 与常规冒烟不同，这里**不 mock /api** —— 要验的正是真实后端返回
 * （rag|bazi|wuxing 的 status 把结果放在 msg 而非 data）能否被前端正确解析。
 * 因此同进程起干净 vite（5178），沿用 vite.config.ts 里指向 8088 的代理。
 */
import { createRequire } from 'node:module'
import { pathToFileURL } from 'node:url'
import path from 'node:path'

const ROOT = 'E:/Projects/HTLB-Platform/htlb-console'
const PORT = 5178

const reqConsole = createRequire(ROOT + '/package.json')
const reqWs = createRequire('C:/Users/33908/.workbuddy/binaries/node/workspace/package.json')

let createServer
try {
  ;({ createServer } = reqConsole('vite'))
} catch {
  ;({ createServer } = await import(pathToFileURL(reqConsole.resolve('vite')).href))
}
const { chromium } = reqWs('playwright-core')

const server = await createServer({
  configFile: path.join(ROOT, 'vite.config.ts'),
  root: ROOT,
  server: { port: PORT, strictPort: true, host: '127.0.0.1' },
  logLevel: 'warn',
})
await server.listen()
const base = `http://127.0.0.1:${PORT}`
console.log('vite up at', base)

const browser = await chromium.launch({
  executablePath: 'C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe',
  headless: true,
})
const ctx = await browser.newContext({ viewport: { width: 1280, height: 900 } })
const page = await ctx.newPage()
const errors = []
page.on('pageerror', (e) => errors.push(String(e).slice(0, 160)))

let pass = 0
let fail = 0
function check(name, ok, extra = '') {
  console.log(`  ${ok ? 'PASS' : 'FAIL'}  ${name}${extra ? '  | ' + extra : ''}`)
  ok ? pass++ : fail++
}

async function waitText(txt, timeout = 20000) {
  try {
    await page.waitForFunction((t) => document.body.innerText.includes(t), txt, { timeout })
    return true
  } catch {
    return false
  }
}

async function visit(route) {
  await page.goto(base + route, { waitUntil: 'domcontentloaded' })
  await page.waitForTimeout(1200)
}

// ---------- 八字排盘 ----------
console.log('\n[/bazi] 八字排盘')
await visit('/bazi')
const baziOnline = await waitText('服务在线')
const baziOffline = await waitText('服务离线', 3000)
const baziPillar = await waitText('日主', 25000)
check('显示「服务在线」', baziOnline)
check('不显示「服务离线」', !baziOffline)
check('自动起算并渲染命盘（出现「日主」）', baziPillar)
await page.screenshot({ path: 'E:/Projects/HTLB-Platform/tools/_shot_bazi_fixed.png', fullPage: false })

// ---------- 五行人格 ----------
console.log('\n[/wuxing] 五行人格')
await visit('/wuxing')
const wuxingPillar = await waitText('日主', 25000)
const wuxingOffline = await waitText('服务离线', 3000)
check('自动起算（出现「日主」）', wuxingPillar)
check('不显示「服务离线」', !wuxingOffline)
await page.screenshot({ path: 'E:/Projects/HTLB-Platform/tools/_shot_wuxing_fixed.png', fullPage: false })

// ---------- RAG 检索 ----------
console.log('\n[/rag] RAG 检索')
await visit('/rag')
const ragOffline = await waitText('离线', 3000)
check('不显示离线状态', !ragOffline)
// 真实检索一次
await page.fill('input[type="text"], input:not([type])', '租房押金').catch(() => {})
const btn = page.getByRole('button', { name: /检索|搜索/ }).first()
if (await btn.count()) await btn.click().catch(() => {})
const ragHits = await waitText('条', 25000)
check('真实检索有结果', ragHits)
await page.screenshot({ path: 'E:/Projects/HTLB-Platform/tools/_shot_rag_fixed.png', fullPage: false })

console.log('\n运行时错误:', errors.length ? errors : '无')
console.log(`\n合计 ${pass} PASS / ${fail} FAIL`)

await browser.close()
await server.close()
process.exit(fail === 0 ? 0 : 1)
