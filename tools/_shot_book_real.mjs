/** 真实后端（8088）下的 /book 页截图 + 关键断言 */
import { createRequire } from 'node:module'

const reqWs = createRequire('C:/Users/33908/.workbuddy/binaries/node/workspace/package.json')
const { chromium } = reqWs('playwright-core')

const BASE = 'http://127.0.0.1:5177'
const SHOT = 'E:/Projects/HTLB-Platform/tools'

const results = []
const check = (name, ok) => {
  results.push(`${ok ? 'PASS' : 'FAIL'} ${name}`)
  if (!ok) process.exitCode = 1
}

const browser = await chromium.launch({
  executablePath: 'C:\\Program Files (x86)\\Microsoft\\Edge\\Application\\msedge.exe',
  headless: true,
})

try {
  const page = await browser.newPage({ viewport: { width: 1440, height: 1000 } })
  const errors = []
  page.on('pageerror', (e) => errors.push(String(e)))

  await page.goto(BASE + '/book', { waitUntil: 'networkidle' })
  await page.waitForTimeout(2500)

  check('真实数据-页面标题', await page.getByText('齐民要术 · 知识库').first().isVisible())
  check('真实数据-765 条', await page.getByText('765', { exact: true }).first().isVisible())
  check('真实数据-34 节', await page.getByText('34', { exact: true }).first().isVisible())

  const secCount = await page.locator('aside button').count()
  check(`真实数据-目录 34 节按钮（实际 ${secCount}）`, secCount === 34)

  const entryCount = await page.locator('a[href^="/entry/"]').count()
  check(`真实数据-首节条目渲染（实际 ${entryCount}）`, entryCount > 0)

  await page.screenshot({ path: `${SHOT}/_shot_book_real_1.png`, fullPage: false })
  await page.screenshot({ path: `${SHOT}/_shot_book_real_full.png`, fullPage: true })

  // 检索：真实接口
  await page.locator('input[placeholder*="安全带"]').fill('押金')
  await page.getByRole('button', { name: '检索' }).click()
  await page.waitForTimeout(2500)
  const hit = await page.locator('a[href^="/entry/"]').count()
  check(`真实数据-检索「押金」命中（实际 ${hit}）`, hit > 0)
  await page.screenshot({ path: `${SHOT}/_shot_book_real_search.png`, fullPage: false })

  check('无页面运行时错误', errors.length === 0)
  if (errors.length) results.push('  ERRORS: ' + errors.join(' | '))
} finally {
  await browser.close()
}

console.log('===== RESULT =====')
console.log(results.join('\n'))
