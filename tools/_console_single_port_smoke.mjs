/**
 * 双栈收敛冒烟：React 控制台由后端 8088 单端口托管在 /console/** 下。
 *
 * 与常规冒烟不同，这里**不起 vite** —— 直接打后端托管的构建产物，
 * 要验的正是「单端口部署」本身：
 *   ① /console/ 能出壳
 *   ② /console/<前端路由> 深链能直接打开（SPA fallback）
 *   ③ assets 走 /console/assets/ 前缀能取到
 *   ④ 同源 /api 请求可用（八字页自动起算 = 真实数据链路通）
 */
import { createRequire } from 'node:module'

const reqWs = createRequire('C:/Users/33908/.workbuddy/binaries/node/workspace/package.json')
const { chromium } = reqWs('playwright-core')

const BASE = 'http://127.0.0.1:8088/console'

const browser = await chromium.launch({
  executablePath: 'C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe',
  headless: true,
})
const ctx = await browser.newContext({ viewport: { width: 1440, height: 900 } })
const page = await ctx.newPage()

const pageErrors = []
const badAssets = []
page.on('pageerror', (e) => pageErrors.push(String(e).slice(0, 160)))
page.on('response', (r) => {
  const u = r.url()
  if (u.includes('/console/assets/') && r.status() >= 400) badAssets.push(`${r.status()} ${u}`)
})

let pass = 0
let fail = 0
function check(name, ok, extra = '') {
  console.log(`  ${ok ? 'PASS' : 'FAIL'}  ${name}${extra ? '  | ' + extra : ''}`)
  ok ? pass++ : fail++
}

async function waitText(txt, timeout = 25000) {
  try {
    await page.waitForFunction((t) => document.body.innerText.includes(t), txt, { timeout })
    return true
  } catch {
    return false
  }
}

async function mounted() {
  try {
    await page.waitForFunction(
      () => {
        const r = document.getElementById('root')
        return !!r && r.children.length > 0
      },
      null,
      { timeout: 20000 },
    )
    return true
  } catch {
    return false
  }
}

console.log('== 单端口控制台冒烟 (8088 /console) ==')

// ① 根路径出壳
await page.goto(BASE + '/', { waitUntil: 'domcontentloaded' })
check('/console/ 应用挂载', await mounted())
check('/console/ 侧栏渲染（首页检索）', await waitText('首页检索'))

// ② 深链：八字排盘（确定性测算，进页面自动起算 → 顺带验证同源 /api）
await page.goto(BASE + '/bazi', { waitUntil: 'domcontentloaded' })
check('/console/bazi 深链挂载', await mounted())
check('八字页自动起算（日主与强弱）', await waitText('日主与强弱', 30000))
check('八字页未显示离线告警', !(await waitText('服务离线', 1500)))

// ③ 深链：日历通书（G 模块 1095 天真实数据）
await page.goto(BASE + '/calendar', { waitUntil: 'domcontentloaded' })
check('/console/calendar 深链挂载', await mounted())
check('日历页渲染（日历通书）', await waitText('日历通书'))

// ④ 深链：RAG 检索
await page.goto(BASE + '/rag', { waitUntil: 'domcontentloaded' })
check('/console/rag 深链挂载', await mounted())

// ⑤ 侧栏导航：点「八字排盘」跳转，验证 basename 生效（不会跳到 /bazi 丢前缀）
await page.goto(BASE + '/', { waitUntil: 'domcontentloaded' })
await waitText('首页检索')
const nav = page.locator('text=八字排盘').first()
if (await nav.count()) {
  await nav.click()
  await page.waitForTimeout(1500)
  check('侧栏点击后 URL 保留 /console 前缀', page.url().includes('/console/bazi'), page.url())
} else {
  check('侧栏点击后 URL 保留 /console 前缀', false, '未找到导航项')
}

check('无 JS 运行时错误', pageErrors.length === 0, pageErrors.join(' ; '))
check('assets 无 4xx/5xx', badAssets.length === 0, badAssets.join(' ; '))

await page.screenshot({ path: 'tools/_shot_console_single_port.png', fullPage: false })
console.log(`\n结果: ${pass} PASS / ${fail} FAIL`)
await browser.close()
process.exit(fail === 0 ? 0 : 1)
