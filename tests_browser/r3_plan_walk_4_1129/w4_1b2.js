// Lane W4 row 1b/1i: every paper card / row with its figure and the date text inside the same card. Stack A 4173, build 3f0c90a00.
const { chromium } = require('playwright'); const OUT = '/home/user/OptionsForOptions2/docs/design/next-batch-2026-11-26/screens-w4'; const M = 'http://127.0.0.1:4173'
const sleep = (ms) => new Promise((r) => setTimeout(r, ms))
;(async () => { const browser = await chromium.launch(); const page = await (await browser.newContext({ viewport: { width: 1366, height: 1000 } })).newPage()
  const T = async () => (await page.locator('body').innerText()).replace(/\n+/g, ' | ')
  for (const [n, u] of [['live', '/strategies/live-strategies'], ['my', '/strategies/my-strategies']]) {
    await page.goto(M + u); await sleep(10000)
    const cards = await page.locator('li, article, tr, [class*=card]').evaluateAll(x => { const s = new Set(); return x.map(e => e.innerText.replace(/\s+/g, ' ').trim()).filter(t => /#\d+/.test(t) && t.length < 600 && !s.has(t) && s.add(t)) })
    console.log(`== ${n}: ${cards.length} cards`); cards.slice(0, 20).forEach(c => console.log('  -', c.slice(0, 330)))
    const t = await T(); console.log('  paused sentences:', JSON.stringify(t.match(/Paper P&L paused[^|]*/g)), '| banner:', JSON.stringify(t.match(/Market closed[^|]*/g)))
    await page.screenshot({ path: `${OUT}/w4-1b-${n}.jpg`, type: 'jpeg', quality: 50, fullPage: true }) }
  await page.goto(M + '/positions/current-positions'); await sleep(10000); await page.getByRole('button', { name: /^Paper$/ }).first().click().catch(() => {}); await sleep(2500)
  let t = await T(); const i = t.indexOf('Paper P&L'); console.log('== positions Paper P&L:', t.slice(Math.max(0, i - 100), i + 420)); console.log('  paused sentences:', JSON.stringify(t.match(/Paper P&L paused[^|]*/g)))
  await page.screenshot({ path: `${OUT}/w4-1b-positions.jpg`, type: 'jpeg', quality: 50, fullPage: true })
  for (const id of [4, 3]) { await page.goto(`${M}/strategy/builder?strategy=${id}`); await sleep(9000); t = await T(); const j = t.search(/P&L/); console.log(`== builder #${id}:`, t.slice(Math.max(0, j - 150), j + 330)); console.log('  paused:', JSON.stringify(t.match(/Paper P&L paused[^|]*/g)), '| closed sentence:', JSON.stringify(t.match(/This trade is closed[^|]*/g)))
    await page.screenshot({ path: `${OUT}/w4-1b-builder${id}.jpg`, type: 'jpeg', quality: 50, fullPage: true }) }
  await browser.close() })()
