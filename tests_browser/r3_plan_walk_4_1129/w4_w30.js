// Lane W4 W-30 steps 2 and 6 on stack A (#6 monthly, #7 weekly, plans from "R2 test"), build 3f0c90a00.
const { chromium } = require('playwright'); const OUT = '/home/user/OptionsForOptions2/docs/design/next-batch-2026-11-26/screens-w4'; const M = 'http://127.0.0.1:4173'
const sleep = (ms) => new Promise((r) => setTimeout(r, ms))
;(async () => { const b = await chromium.launch(); const p = await (await b.newContext({ viewport: { width: 1366, height: 900 } })).newPage()
  const T = async () => (await p.locator('body').innerText()).replace(/\n+/g, ' | ')
  for (const sid of [6, 7]) { await p.goto(`${M}/strategy/builder?strategy=${sid}`); await sleep(8000); console.log(`step 2 builder #${sid}:`, JSON.stringify((await T()).match(/(Stop|Target): [^|]*/g)?.slice(0, 4))) }
  await p.goto(M + '/positions/current-positions'); await sleep(9000); await p.getByRole('button', { name: /^Paper$/ }).first().click().catch(() => {}); await sleep(2000); console.log('step 2 Positions Stop lines:', JSON.stringify((await T()).match(/Stop[^|]*/g)?.filter(x => /\d/.test(x)).slice(0, 8)))
  // step 6: the request goes out and its answer is dropped
  await p.route('**/api/strategies/6/adjustment-plan', async (r) => { if (r.request().method() === 'PUT') { await r.fetch(); await r.abort('connectionreset') } else await r.continue() })
  await p.goto(`${M}/strategy/builder?strategy=6`); await sleep(8000); await p.getByRole('button', { name: /Edit plan/ }).first().click(); await sleep(2500)
  const inp = p.getByRole('dialog').first().locator('input:not([type=time]):not([type=date])'); console.log('step 6 sheet before:', JSON.stringify(await inp.evaluateAll(x => x.map(e => e.value))))
  await inp.nth(0).fill('35'); await p.getByRole('button', { name: /Save plan/ }).click(); await sleep(6000); console.log('   after click (answer dropped): dialog/page lines:', JSON.stringify((await T()).match(/[^|]*(could not|Not saved|not saved|Saved|saved)[^|]*/g)?.slice(0, 3)))
  await p.unroute('**/api/strategies/6/adjustment-plan'); await p.reload(); await sleep(8000); const pl = await (await p.request.get(`${M}/api/strategies/6/adjustment-plan`)).json(); console.log('   after reload, server plan:', JSON.stringify({ playbook_id: pl.plan.playbook_id, target: pl.plan.target, stop: pl.plan.stop, stop_rupees: pl.plan.stop_rupees, max_adjustments: pl.plan.max_adjustments, time_exit: pl.plan.time_exit }))
  await p.screenshot({ path: `${OUT}/w4-w30-step6-reload.jpg`, type: 'jpeg', quality: 45 }); await b.close() })()
