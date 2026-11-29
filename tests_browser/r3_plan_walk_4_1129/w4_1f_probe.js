const { chromium } = require('playwright'); const M = 'http://127.0.0.1:4173'
;(async () => { const b = await chromium.launch(); const p = await (await b.newContext()).newPage(); const u = []; p.on('request', r => { if (/\/api\//.test(r.url())) u.push(r.method() + ' ' + r.url().replace(M, '')) })
  await p.goto(M + '/alerts/history'); await p.waitForTimeout(7000); console.log([...new Set(u)].join('\n')); const t = (await p.locator('body').innerText()).replace(/\n+/g, ' | '); console.log(t.slice(0, 900)); await b.close() })()
