/**
 * 触发 /chat 页（新引入 @react-three/fiber / drei）的依赖预打包，
 * 确认 vite 优化器这次能顺利 commit —— 上一轮它就是在 rm 临时目录时崩的。
 */
import { createRequire } from 'node:module'

const reqWs = createRequire('C:/Users/33908/.workbuddy/binaries/node/workspace/package.json')
const { chromium } = reqWs('playwright-core')

const browser = await chromium.launch({
  executablePath: 'C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe',
  headless: true,
})
const page = await (await browser.newContext({ viewport: { width: 1280, height: 800 } })).newPage()
const errs = []
page.on('pageerror', (e) => errs.push(String(e).slice(0, 120)))

await page.goto('http://127.0.0.1:5177/chat', { waitUntil: 'domcontentloaded' })
await page.waitForTimeout(12000)
const txt = await page.evaluate(() => document.body.innerText)
console.log('/chat 内容长度:', txt.length)
console.log('JS 错误:', errs.length ? errs.join(' | ') : '无')
await browser.close()
