const { chromium } = require('playwright'); const M = 'http://127.0.0.1:4173'
const sleep = (ms) => new Promise((r) => setTimeout(r, ms))
;(async () => { const browser = await chromium.launch(); const page = await (await browser.newContext({ viewport: { width: 1366, height: 900 } })).newPage()
  const T = async () => (await page.locator('body').innerText()).replace(/\n+/g, ' | ')
  await page.goto(M + '/strategy/builder?strategy=1'); await sleep(10000); let t = await T(); console.log('builder #1 Plan watch rows:', JSON.stringify((t.match(/(Target|Stop)[^|]*\t[^|]*/g) || []).slice(0, 6).map(s => s.replace(/\s+/g, ' ').slice(0, 170))))
  await page.screenshot({ path: '/tmp/claude-0/sp3/d8-builder.jpg', type: 'jpeg', quality: 50, fullPage: true })
  await page.goto(M + '/positions/current-positions'); await sleep(9000); await page.getByRole('button', { name: /^Paper$/ }).first().click().catch(() => {}); await sleep(2000); t = await T(); console.log('Positions plan-watch rows:', JSON.stringify((t.match(/(Target|Stop)[^|]*\t[^|]*/g) || []).slice(0, 4).map(s => s.replace(/\s+/g, ' ').slice(0, 170))))
  await browser.close() })()
