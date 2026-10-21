/**
 * 快速核对 5177 dev server 的侧栏是否为最新导航：
 * ① 确定性测算分组内的条目顺序（八字→五行→奇门）
 * ② 是否存在「智能体」分组（智能对话 / 命理问事）
 * ③ /divination 路由是否还活着（八卦动画页）
 */
import { createRequire } from 'node:module'

const reqWs = createRequire('C:/Users/33908/.workbuddy/binaries/node/workspace/package.json')
const { chromium } = reqWs('playwright-core')

const browser = await chromium.launch({
  executablePath: 'C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe',
  headless: true,
})
const page = await (await browser.newContext({ viewport: { width: 1440, height: 900 } })).newPage()

await page.goto('http://127.0.0.1:5177/bazi', { waitUntil: 'domcontentloaded' })
await page.waitForTimeout(4000)
const nav = await page.evaluate(() => document.body.innerText)

const orderOk = nav.indexOf('八字排盘') < nav.indexOf('五行人格') && nav.indexOf('五行人格') < nav.indexOf('奇门排盘')
console.log('侧栏含 智能对话:', nav.includes('智能对话'))
console.log('侧栏含 命理问事:', nav.includes('命理问事'))
console.log('确定性测算顺序 八字→五行→奇门:', orderOk)

await page.goto('http://127.0.0.1:5177/divination', { waitUntil: 'domcontentloaded' })
await page.waitForTimeout(4000)
const div = await page.evaluate(() => document.body.innerText)
console.log('/divination 页面存活:', div.length > 100, '| 含八卦动画标题:', div.includes('先天八卦'))

await browser.close()
