/**
 * 齐民要术 · 知识库页（/book）浏览器冒烟测试
 * 同进程起干净 vite server + Edge 无头 + mock /api/**
 */
import { createRequire } from 'node:module'
import { pathToFileURL } from 'node:url'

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
const PORT = 5179
const BASE = `http://127.0.0.1:${PORT}`
const SHOT = 'E:/Projects/HTLB-Platform/tools'

const results = []
const check = (name, ok) => {
  results.push(`${ok ? 'PASS' : 'FAIL'} ${name}`)
  if (!ok) process.exitCode = 1
}

const SECTIONS = [
  { sectionNo: 1, title: '不要早死', entryCount: 2, intro: '先把命保住' },
  { sectionNo: 2, title: '不要慢慢死', entryCount: 1, intro: '慢性病管理' },
]

const ENTRY = (no, sec, title) => ({
  entryKey: `s${sec}e${no}`,
  entryNo: no,
  sectionNo: sec,
  sectionTitle: sec === 1 ? '不要早死' : '不要慢慢死',
  title,
  plain: '这是一条带证据分级的建议正文，用于验证卡片渲染。',
  grade: 'A',
  scope: '死亡率',
  costMoney: '0',
  costTime: '少',
  costWill: '些',
  ratio: '极大',
  isDispute: 0,
})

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
  const page = await browser.newPage({ viewport: { width: 1440, height: 900 } })
  const errors = []
  page.on('pageerror', (e) => errors.push(String(e)))

  await page.route('**/api/**', (route) => {
    const url = route.request().url()
    const json = (body) => route.fulfill({ json: body })
    if (url.includes('/api/htlb/stats')) {
      return json({
        code: 0,
        data: { entries: 765, sections: 34, dispute: 88, syncedAt: '2026-10-20 17:32:22', grades: { A: 495, B: 218, C: 52 } },
      })
    }
    if (url.includes('/api/htlb/sections')) return json({ code: 0, data: SECTIONS })
    if (url.includes('/api/htlb/entries')) {
      const sec = url.includes('sectionNo=2') ? 2 : 1
      const rows = sec === 1 ? [ENTRY(1, 1, '系安全带'), ENTRY(2, 1, '打疫苗')] : [ENTRY(1, 2, '控血压')]
      return json({ code: 0, total: rows.length, rows })
    }
    if (url.includes('/api/htlb/search')) {
      return json({ code: 0, total: 1, rows: [ENTRY(4, 19, '被裁了怎么办')] })
    }
    if (url.includes('/api/htlb/decisions')) return json({ code: 0, data: [] })
    if (url.includes('/api/htlb/mini/status')) {
      return json({ code: 0, data: { available: false, status: 'offline' } })
    }
    return json({ code: 0, data: {} })
  })

  await page.goto(BASE + '/', { waitUntil: 'networkidle' })
  await page.waitForTimeout(1000)

  // 1. 左侧栏存在「齐民要术」入口（SidebarNav 的 NavItem 是 div，不是 button）
  const navBook = page.getByText('齐民要术', { exact: true }).first()
  check('侧栏「齐民要术」入口可见', await navBook.isVisible())
  await page.screenshot({ path: `${SHOT}/_shot_book_1_sidebar.png` })

  // 2. 点击 → SPA 跳到 /book
  await navBook.click()
  await page.waitForTimeout(1500)
  check('路由跳转到 /book', page.url().includes('/book'))

  // 3. 面包屑高亮
  check('面包屑显示「齐民要术」', await page.locator('header').getByText('齐民要术').first().isVisible())

  // 4. 页面标题
  check('页面标题「齐民要术 · 知识库」', await page.getByText('齐民要术 · 知识库').first().isVisible())

  // 5. 3D 竹简动画容器
  check('3D 动画容器渲染', await page.locator('.qa3d-scene').first().isVisible())
  check('金印文字渲染', await page.locator('.qa3d-seal').first().isVisible())

  // 6. 全库统计
  check('统计-条目 765', await page.getByText('765', { exact: true }).first().isVisible())
  check('统计-争议 88', await page.getByText('88', { exact: true }).first().isVisible())

  // 7. 目录：2 节
  check('目录-第01节', await page.getByText('不要早死').first().isVisible())
  check('目录-第02节', await page.getByText('不要慢慢死').first().isVisible())

  // 8. 默认加载第 1 节的条目
  check('默认加载第1节条目-系安全带', await page.getByText('系安全带').first().isVisible())
  check('默认加载第1节条目-打疫苗', await page.getByText('打疫苗').first().isVisible())
  check('条目成本标签渲染', await page.getByText('钱 0').first().isVisible())
  await page.screenshot({ path: `${SHOT}/_shot_book_2_page.png`, fullPage: true })

  // 9. 切到第 2 节
  await page.getByRole('button', { name: /不要慢慢死/ }).first().click()
  await page.waitForTimeout(1200)
  check('切换第2节-控血压', await page.getByText('控血压').first().isVisible())

  // 10. 检索模式
  await page.locator('input[placeholder*="安全带"]').fill('被裁')
  await page.getByRole('button', { name: '检索' }).click()
  await page.waitForTimeout(1200)
  check('检索结果渲染-被裁了怎么办', await page.getByText('被裁了怎么办').first().isVisible())
  check('检索模式显示「返回目录」', await page.getByText('返回目录').first().isVisible())
  await page.screenshot({ path: `${SHOT}/_shot_book_3_search.png`, fullPage: true })

  // 11. 返回目录
  await page.getByText('返回目录').first().click()
  await page.waitForTimeout(1200)
  check('返回目录恢复第2节', await page.getByText('控血压').first().isVisible())

  // 12. 悬浮球收起态不再拦截页面点击，但球体本身仍可展开菜单
  const fab = page.locator('div.fixed.z-40 button').first()
  check('悬浮球球体仍可见', await fab.isVisible())
  await fab.click()
  await page.waitForTimeout(1200)
  check('悬浮球菜单可展开(6项)', (await page.locator('div.fixed.z-40 a').count()) === 6)
  await page.keyboard.press('Escape')
  await page.screenshot({ path: `${SHOT}/_shot_book_4_fab.png` })

  // 13. 无 JS 运行时错误
  check('无页面运行时错误', errors.length === 0)
  if (errors.length) results.push('  ERRORS: ' + errors.join(' | '))
} finally {
  await browser.close()
  await server.close()
}

console.log('===== RESULT =====')
console.log(results.join('\n'))
