// Lane W4 row 1i: exact counts of the paused sentence per page (full page text). Stack A 4173, build 3f0c90a00.
const { chromium } = require('playwright'); const M = 'http://127.0.0.1:4173'; const sleep = (ms) => new Promise((r) => setTimeout(r, ms))
;(async () => { const b = await chromium.launch(); const page = await (await b.newContext({ viewport: { width: 1366, height: 1000 } })).newPage()
  for (const [n, u, paper] of [['Home', '/home/overview'], ['Positions (Paper)', '/positions/current-positions?tab=paper', 0], ['Live Strategies', '/strategies/live-strategies'], ['My Strategies', '/strategies/my-strategies']]) {
    await page.goto(M + u); await sleep(10000); const t = (await page.locator('body').innerText()).replace(/\n+/g, ' | '); const at = new Date().toLocaleTimeString('en-GB', { timeZone: 'Asia/Kolkata' })
    const withTime = t.match(/Paper P&L paused - prices not live, as of [^|]*?IST/g) || []; const noTime = (t.match(/Paper P&L paused - prices not live(?!, as of)/g) || []).length; const notConn = (t.match(/Paper P&L paused - live prices are not connected/g) || []).length
    console.log(`${n} (read ${at} IST): with time ${withTime.length} ${JSON.stringify(withTime)}; without time ${noTime}; "live prices are not connected" ${notConn}; left out: ${JSON.stringify(t.match(/\d+ strateg\w+ left out[^|]*/g))}; paused cards: ${(t.match(/Total P&L \| — \||P&L — ·/g) || []).length}`) }
  await b.close() })()
