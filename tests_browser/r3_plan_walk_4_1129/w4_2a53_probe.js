const { chromium } = require('playwright'); const M = 'http://127.0.0.1:4174'
;(async () => { const b = await chromium.launch(); const p = await (await b.newContext({ viewport: { width: 1366, height: 900 } })).newPage()
  await p.goto(M + '/positions/adjustment-opportunities'); await p.waitForTimeout(8000); await p.getByText('Compare approaches').first().click(); await p.waitForTimeout(8000)
  console.log('url', p.url().replace(M, '')); const t = (await p.locator('body').innerText()).replace(/\n+/g, ' | '); console.log(t.slice(0, 1800)); console.log('buttons', JSON.stringify(await p.getByRole('button').evaluateAll(x => x.map(e => e.innerText.trim().replace(/\s+/g, ' ')).filter(Boolean).slice(0, 30))))
  await b.close() })()
