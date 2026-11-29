// Lane W4 row 1i: where each paused sentence sits on Positions, Live Strategies, My Strategies, Home (context 160 chars each side). Stack A, build 3f0c90a00.
const { chromium } = require('playwright'); const M = 'http://127.0.0.1:4173'
const sleep = (ms) => new Promise((r) => setTimeout(r, ms))
;(async () => { const browser = await chromium.launch(); const page = await (await browser.newContext({ viewport: { width: 1366, height: 1000 } })).newPage()
  const T = async () => (await page.locator('body').innerText()).replace(/\n+/g, ' | ')
  for (const [n, u, paper] of [['Home', '/home/overview'], ['Positions', '/positions/current-positions', 1], ['Live', '/strategies/live-strategies'], ['My', '/strategies/my-strategies']]) {
    await page.goto(M + u); await sleep(10000); if (paper) { await page.getByRole('button', { name: /^Paper$/ }).first().click().catch(() => {}); await sleep(2500) }
    const t = await T(); const re = /paused|left out/g; let m; const out = []; while ((m = re.exec(t))) out.push(t.slice(Math.max(0, m.index - 110), m.index + 110))
    console.log(`== ${n} (${new Date().toLocaleTimeString('en-GB', { timeZone: 'Asia/Kolkata' })} IST): ${out.length} hits`); out.forEach(o => console.log('   ...' + o + '...')) }
  await browser.close() })()
