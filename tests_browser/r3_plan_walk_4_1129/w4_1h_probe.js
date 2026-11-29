const { chromium } = require('playwright'); const M = 'http://127.0.0.1:4173'
;(async () => { const b = await chromium.launch(); const p = await (await b.newContext({ viewport: { width: 1366, height: 1000 } })).newPage()
  await p.goto(M + '/strategies/adjustments'); await p.waitForTimeout(7000); let t = (await p.locator('body').innerText()).replace(/\n+/g, ' | '); console.log(t.slice(0, 1500))
  console.log('buttons:', JSON.stringify(await p.getByRole('button').evaluateAll(x => x.map(e => e.innerText.trim()).filter(Boolean).slice(0, 40))))
  await b.close() })()
