/**
 * AgentFab 智能体悬浮球浏览器冒烟测试（一次性 runner）
 * 同进程起干净 vite server + Edge 无头 + mock /api/**
 */
import { createRequire } from 'node:module'
import { pathToFileURL } from 'node:url'

// vite 在 htlb-console/node_modules，playwright-core 在受管 node workspace
const reqConsole = createRequire('E:/Projects/HTLB-Platform/htlb-console/package.json')
const reqWs = createRequire('C:/Users/33908/.workbuddy/binaries/node/workspace/package.json')

let createServer
try {
  ;({ createServer } = reqConsole('vite'))
} catch {
  const vitePath = reqConsole.resolve('vite')
  ;({ createServer } = await import(pathToFileURL(vitePath).href))
}
const { chromium } = reqWs('playwright-core')

const PROJ = 'E:/Projects/HTLB-Platform/htlb-console'
const PORT = 5178
const BASE = `http://127.0.0.1:${PORT}`
const SHOT = 'E:/Projects/HTLB-Platform/tools'

const results = []
const check = (name, ok) => {
  results.push(`${ok ? 'PASS' : 'FAIL'} ${name}`)
  if (!ok) process.exitCode = 1
}

const server = await createServer({
  configFile: PROJ + '/vite.config.ts',
  root: PROJ,
  server: { port: PORT, strictPort: true, host: '127.0.0.1' },
  logLevel: 'warn',
})
await server.listen()

const browser = await chromium.launch({
  executablePath: 'C:\\Program Files (x86)\\Microsoft\\Edge\\Application\\msedge.exe',
  headless: true,
})

try {
  const page = await browser.newPage({ viewport: { width: 1280, height: 800 } })

  await page.route('**/api/**', (route) => {
    const url = route.request().url()
    const json = (body) => route.fulfill({ json: body })
    if (url.includes('/api/htlb/search')) {
      return json({
        code: 0,
        total: 1,
        rows: [
          {
            entryKey: 'k1', title: '被裁了怎么办', sectionNo: '3', entryNo: '12',
            grade: 'A', scope: '金钱', costMoney: '0', costTime: '少', costWill: '些',
            ratio: '大', sectionTitle: '失业与裁员', plain: '先领失业金，再谈转型。', isDispute: 0,
          },
        ],
      })
    }
    if (url.includes('/api/htlb/sections')) return json({ code: 0, data: [] })
    if (url.includes('/api/htlb/decisions')) return json({ code: 0, data: [] })
    if (url.includes('/api/htlb/mini/status')) {
      return json({ code: 0, data: { available: true, status: 'ready', detail: '本地模型就绪', model: 'qwen2.5:7b' } })
    }
    if (url.includes('/api/htlb/mini/chat')) {
      return json({
        code: 0,
        data: {
          content: '换工作这件事，先看证据：\n1. 先算三个月口粮钱；\n2. 再评估技能迁移成本。',
          model: 'qwen2.5:7b', provider: 'mini', readOnly: true,
          citations: [
            { rank: 1, title: '被裁了怎么办', source: '第3章第12条', grade: 'A' },
            { rank: 2, title: '押金不退怎么处理', source: '第5章第8条', grade: 'B' },
          ],
          tools: ['search_entries', 'bazi_paipan'],
          usage: { tokens: 512 }, elapsedMs: 1234,
        },
      })
    }
    return json({ code: 0, data: {} })
  })

  await page.goto(BASE + '/', { waitUntil: 'networkidle' })
  await page.waitForTimeout(1200)

  const ball = page.locator('div.fixed.bottom-8 button').first()

  // 1. 悬浮球渲染
  check('悬浮球可见', await ball.isVisible())
  await page.screenshot({ path: `${SHOT}/_shot_1_ball.png` })

  // 2. 展开径向菜单（hover 才出标签；注意 <a> 包裹层零尺寸，可点击体是内部 button）
  await ball.click()
  await page.waitForTimeout(1000)
  const items = page.locator('div.fixed.bottom-8 a')
  check('菜单项数量=6', (await items.count()) === 6)
  const itemBtns = page.locator('div.fixed.bottom-8 button') // nth(0)=触发器, 1..6=菜单项
  check('按钮总数=7', (await itemBtns.count()) === 7)
  await itemBtns.nth(1).hover()
  await page.waitForTimeout(300)
  check('智能问答标签', await page.getByText('智能问答', { exact: true }).first().isVisible())
  await itemBtns.nth(2).hover()
  await page.waitForTimeout(300)
  check('决策记录标签', await page.getByText('决策记录', { exact: true }).first().isVisible())
  await page.screenshot({ path: `${SHOT}/_shot_2_menu.png` })

  // 3. 点击智能问答 → 对话抽屉
  await itemBtns.nth(1).click()
  await page.waitForTimeout(800)
  check('问答抽屉打开', await page.getByText('智能体问答').isVisible())
  check('状态徽标-在线', await page.getByText('在线').isVisible())
  check('模型名展示', await page.getByText('qwen2.5:7b').first().isVisible())
  await page.screenshot({ path: `${SHOT}/_shot_3_chat.png` })

  // 4. 发送问题 → mock 回复 + 引用 + 工具
  await page.locator('input[placeholder*="该不该做"]').fill('今年适合换工作吗')
  await page.locator('button[aria-label="发送"]').click()
  await page.waitForTimeout(1500)
  check('用户消息上屏', await page.getByText('今年适合换工作吗', { exact: true }).first().isVisible())
  check('智能体回复上屏', await page.getByText('换工作这件事，先看证据：').isVisible())
  check('引用来源渲染', await page.getByText('[1] 被裁了怎么办 · 第3章第12条 · A').isVisible())
  check('工具徽章渲染', await page.getByText('search_entries').first().isVisible())
  check('耗时展示', await page.getByText('qwen2.5:7b · 1234ms').isVisible())
  await page.screenshot({ path: `${SHOT}/_shot_4_reply.png` })

  // 5. Esc 关闭抽屉，悬浮球回归
  await page.keyboard.press('Escape')
  await page.waitForTimeout(500)
  check('Esc关闭抽屉', !(await page.getByText('智能体问答').isVisible()))
  check('悬浮球回归', await ball.isVisible())

  // 6. 路由项 SPA 跳转（无整页刷新）
  await ball.click()
  await page.waitForTimeout(1000)
  await page.locator('div.fixed.bottom-8 button').nth(2).click()
  await page.waitForTimeout(1200)
  check('SPA路由到/decisions', page.url().includes('/decisions'))
  check('路由后悬浮球仍在', await ball.isVisible())
  await page.screenshot({ path: `${SHOT}/_shot_5_route.png` })
} finally {
  await browser.close()
  await server.close()
}

console.log('===== RESULT =====')
console.log(results.join('\n'))
