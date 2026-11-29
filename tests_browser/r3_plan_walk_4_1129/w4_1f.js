// Lane W4 row 1f (I-60): Alerts History, one half failed by a browser route (502), the other half untouched. Stack A 4173, build 3f0c90a00.
const { chromium } = require('playwright'); const OUT = '/home/user/OptionsForOptions2/docs/design/next-batch-2026-11-26/screens-w4'; const M = 'http://127.0.0.1:4173'
;(async () => { const b = await chromium.launch()
  for (const [tag, pat] of [['records-failed', '**/api/paper/alerts/records'], ['answered-failed', '**/api/alerts/answered*'], ['none-failed', null]]) {
    const p = await (await b.newContext({ viewport: { width: 1366, height: 800 } })).newPage(); if (pat) await p.route(pat, r => (process.env.MODE === '502' ? r.fulfill({ status: 502, contentType: 'text/plain', body: 'Bad Gateway' }) : r.abort('connectionreset')))
    await p.goto(M + '/alerts/history'); await p.waitForTimeout(8000); const t = (await p.locator('body').innerText()).replace(/\n+/g, ' | '); const i = t.indexOf('Answered alerts')
    console.log(`== ${tag}:`, t.slice(i, i + 420)); console.log('   Retry buttons:', await p.getByRole('button', { name: /Retry|Try again/ }).count(), '| sentence count:', (t.match(/The page could not get an answer from the server\./g) || []).length)
    await p.screenshot({ path: `${OUT}/w4-1f-${process.env.MODE === '502' ? '502-' : 'abort-'}${tag}.jpg`, type: 'jpeg', quality: 55 }) }
  await b.close() })()
