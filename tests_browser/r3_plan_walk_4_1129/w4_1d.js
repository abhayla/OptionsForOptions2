// Lane W4 row 1d: the dismissed opportunity row on Adjustments and Live Strategies (stack B 4174). TAG names the case (reason|none).
const { chromium } = require('playwright'); const OUT = '/home/user/OptionsForOptions2/docs/design/next-batch-2026-11-26/screens-w4'; const M = 'http://127.0.0.1:4174'; const TAG = process.argv[2] || 'x'
const sleep = (ms) => new Promise((r) => setTimeout(r, ms))
;(async () => { const browser = await chromium.launch(); const page = await (await browser.newContext({ viewport: { width: 1366, height: 1000 } })).newPage()
  const api = await (await page.request.get(`${M}/api/adjustment-opportunities`)).json(); console.log('API records:', JSON.stringify(api.groups.flatMap(g => g.records).map(r => ({ id: r.id, outcome: r.outcome, outcome_text: r.outcome_text, dismiss_reason: r.dismiss_reason, reason_text: r.reason_text }))))
  for (const [n, u] of [['adjustments', '/positions/adjustment-opportunities'], ['live', '/strategies/live-strategies']]) {
    await page.goto(M + u); await sleep(9000); 
    const t = (await page.locator('body').innerText()).replace(/\n+/g, ' | '); const hits = []; const re = /dismissed|No reason given|reason/gi; let m; while ((m = re.exec(t))) hits.push(t.slice(Math.max(0, m.index - 90), m.index + 130))
    console.log(`== ${n}: ${hits.length} hits`); hits.slice(0, 6).forEach(h => console.log('   ...' + h + '...'))
    await page.screenshot({ path: `${OUT}/w4-1d-${TAG}-${n}.jpg`, type: 'jpeg', quality: 50, fullPage: true }) }
  await browser.close() })()
