// Lane W4 row 1h (I-88): D-52 empty builder hint, D-54 own playbook Delete (Cancel keeps, Delete removes, no Test button), D-58 zero price on the Stops form. Stack A 4173, build 3f0c90a00.
const { chromium } = require('playwright'); const OUT = '/home/user/OptionsForOptions2/docs/design/next-batch-2026-11-26/screens-w4'; const M = 'http://127.0.0.1:4173'
const sleep = (ms) => new Promise((r) => setTimeout(r, ms))
;(async () => { const browser = await chromium.launch(); const page = await (await browser.newContext({ viewport: { width: 1366, height: 1000 } })).newPage()
  const T = async () => (await page.locator('body').innerText()).replace(/\n+/g, ' | ')
  const pbs = async () => (await (await page.request.get(`${M}/api/playbooks?type=ic`)).json())
  // D-52
  await page.goto(M + '/strategy/builder'); await sleep(7000); let t = await T(); console.log('D-52 builder hint:', JSON.stringify(t.match(/Pick strikes[^|]*/g)), '| Ready-made tab:', /Ready-made/.test(t)); await page.screenshot({ path: `${OUT}/w4-1h-d52.jpg`, type: 'jpeg', quality: 50 })
  // D-54
  await page.goto(M + '/strategies/adjustments'); await sleep(7000)
  const selects = page.locator('select'); console.log('selects:', await selects.count(), JSON.stringify(await selects.evaluateAll(x => x.map(s => [...s.options].map(o => o.text).slice(0, 4)))))
  await selects.nth(0).selectOption({ label: 'Iron condor' }).catch(e => console.log('type select failed', String(e).slice(0, 80))); await sleep(3000)
  console.log('selects now:', JSON.stringify(await selects.evaluateAll(x => x.map(s => [...s.options].map(o => o.text)))))
  await selects.nth(1).selectOption({ label: /W4 own condor playbook/ }).catch(async () => { const o = await selects.nth(1).locator('option').allInnerTexts(); const m = o.find(x => /W4 own/.test(x)); if (m) await selects.nth(1).selectOption({ label: m }) }); await sleep(3000)
  t = await T(); console.log('own playbook view buttons:', JSON.stringify(await page.getByRole('button').evaluateAll(x => x.map(e => e.innerText.trim()).filter(Boolean).slice(0, 30))), '| Test button words:', JSON.stringify(t.match(/Test (this )?playbook[^|]*/g)))
  await page.screenshot({ path: `${OUT}/w4-1h-d54-own.jpg`, type: 'jpeg', quality: 50, fullPage: true })
  const del = page.getByRole('button', { name: /^Delete/ }).first(); console.log('Delete buttons:', await page.getByRole('button', { name: /Delete/ }).count())
  await del.click(); await sleep(1500); { const tt = await T(); const k = tt.indexOf('Delete this'); console.log('after Delete click, confirm text:', k >= 0 ? tt.slice(Math.max(0, k - 60), k + 220) : '<no confirm sentence>', '| buttons:', JSON.stringify(await page.getByRole('button').evaluateAll(x => x.map(e => e.innerText.trim()).filter(Boolean).slice(0, 12)))) }; await page.screenshot({ path: `${OUT}/w4-1h-d54-confirm.jpg`, type: 'jpeg', quality: 50 })
  await page.getByRole('button', { name: /Cancel|Keep/ }).first().click().catch(e => console.log('no Cancel/Keep button')); await sleep(1500); console.log('after Cancel, playbooks:', JSON.stringify((await pbs()).playbooks?.map(p => p.name) ?? await pbs()).slice(0, 300))
  await del.click(); await sleep(1000); await page.getByRole('dialog').getByRole('button', { name: /Delete/ }).click().catch(async () => { await page.getByRole('button', { name: /^Delete/ }).last().click() }); await sleep(3000); console.log('after confirmed Delete, playbooks:', JSON.stringify((await pbs()).playbooks?.map(p => p.name) ?? '').slice(0, 300), '| page:', (await T()).match(/Playbook[^|]*\|[^|]*/)?.[0])
  await page.screenshot({ path: `${OUT}/w4-1h-d54-deleted.jpg`, type: 'jpeg', quality: 50 })
  await browser.close() })()
