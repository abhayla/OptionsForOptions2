// Lane W4 row 57 with a plan: builder of a closed trade that HAS a plan (id passed as argv[2]). Stack A 4173.
const { chromium } = require('playwright'); const OUT = '/home/user/OptionsForOptions2/docs/design/next-batch-2026-11-26/screens-w4'; const M = 'http://127.0.0.1:4173'
;(async () => { const b = await chromium.launch(); const p = await (await b.newContext({ viewport: { width: 1366, height: 900 } })).newPage()
  await p.goto(`${M}/strategy/builder?strategy=${process.argv[2]}`); await p.waitForTimeout(9000); const t = (await p.locator('body').innerText()).replace(/\n+/g, ' | ')
  console.log('closed sentence:', JSON.stringify(t.match(/This trade is closed[^|]*/g)), '| Plan lines:', JSON.stringify(t.match(/[^|]*(Plan:|No plan was)[^|]*/g)), '| Plan watch box:', /Plan watch/.test(t), '| Total P&L:', JSON.stringify(t.match(/Total P&L[^|]*\|[^|]*\|[^|]*/)))
  await p.screenshot({ path: `${OUT}/w4-2a-r57-closed-with-plan.jpg`, type: 'jpeg', quality: 45 }); await b.close() })()
