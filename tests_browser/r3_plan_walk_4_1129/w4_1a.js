// Lane W4 row 1a: D-14 builder money figure on ADJ-08 (expiry day, stack B 4174), page text next to the server's text. Build 3f0c90a00.
const { chromium } = require('playwright'); const OUT = process.env.OUT || '/home/user/OptionsForOptions2/docs/design/next-batch-2026-11-26/screens-w4'; const M = 'http://127.0.0.1:4174'
const sleep = (ms) => new Promise((r) => setTimeout(r, ms))
;(async () => { const browser = await chromium.launch(); const page = await (await browser.newContext({ viewport: { width: 1366, height: 900 } })).newPage()
  const api = await (await page.request.get(`${M}/api/paper/strategies/1`)).json()
  console.log('API:', JSON.stringify(Object.fromEntries(['max_profit_text','profit_left_text','max_profit_hold_text','profit_left_hold_text','max_loss_text','loss_left_text'].map(k => [k, api[k]]))))
  await page.goto(`${M}/strategy/builder?strategy=1`); await sleep(9000)
  const t = (await page.locator('body').innerText()).replace(/\n+/g, ' | ')
  console.log('PAGE money lines:', JSON.stringify((t.match(/[^|]*(Max profit|Profit left|If held to expiry|If exited now)[^|]*\|[^|]*\|?[^|]*/g) || []).slice(0, 10)))
  const i = t.indexOf('Max profit'); console.log('PAGE around Max profit:', t.slice(Math.max(0, i - 80), i + 420))
  await page.screenshot({ path: `${OUT}/w4-1a-builder-adj08.jpg`, type: 'jpeg', quality: 55, fullPage: true })
  await browser.close() })()
