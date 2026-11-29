// Lane W4 row T3-15: 3-row bulk delete + Undo, then each history (builder More > History). Stack A 4173, build 3f0c90a00.
const { chromium } = require('playwright'); const OUT = '/home/user/OptionsForOptions2/docs/design/next-batch-2026-11-26/screens-w4'; const M = 'http://127.0.0.1:4173'
const sleep = (ms) => new Promise((r) => setTimeout(r, ms))
;(async () => { const b = await chromium.launch(); const p = await (await b.newContext({ viewport: { width: 1366, height: 1000 } })).newPage()
  const T = async () => (await p.locator('body').innerText()).replace(/\n+/g, ' | ')
  await p.goto(M + '/strategies/my-strategies'); await sleep(9000)
  for (const n of [1, 2, 3]) await p.getByLabel(new RegExp(`W4 del ${n}`)).first().check().catch(async (e) => console.log('tick fail', n, String(e).split('\n')[0].slice(0, 90)))
  await p.getByRole('button', { name: /Delete selected \(3\)/ }).click(); await sleep(1500); console.log('confirm:', (await T()).match(/[^|]*Delete[^|]*\?[^|]*/g)?.slice(0, 2)); console.log('buttons now:', JSON.stringify(await p.getByRole('button').evaluateAll(x => x.map(e => e.innerText.trim()).filter(Boolean).slice(0, 8)))); const q = p.getByText('Delete 3 strategies?').locator('xpath=ancestor::*[self::div or self::section or self::aside][1]'); await q.getByRole('button', { name: /^Delete$/ }).click(); await sleep(2500)
  let t = await T(); console.log('after delete:', JSON.stringify(t.match(/[^|]*(Undo|deleted)[^|]*/gi)?.slice(0, 3)), '| W4 del rows left:', (t.match(/W4 del \d/g) || []).length)
  await p.getByRole('button', { name: /^Undo/ }).first().click(); await sleep(3000); t = await T(); console.log('after Undo: W4 del rows:', (t.match(/W4 del \d/g) || []).length)
  for (const id of [9, 10, 11]) { await p.goto(`${M}/strategy/builder?strategy=${id}`); await sleep(7000); await p.getByRole('button', { name: /^More/ }).first().click().catch(async () => { console.log('no More button; buttons:', JSON.stringify(await p.getByRole('button').evaluateAll(x => x.map(e => e.innerText.trim()).filter(Boolean).slice(0, 30)))) }); await sleep(1000)
    await p.getByRole('menuitem', { name: /^History$/ }).click().catch(() => console.log('no History menuitem')); await sleep(3000); const d = await p.getByRole('dialog').first().innerText().catch(() => '<none>'); console.log(`#${id} history:`, d.replace(/\s+/g, ' ').slice(0, 400)); await p.screenshot({ path: `${OUT}/w4-2c-t315-history-${id}.jpg`, type: 'jpeg', quality: 45 }) }
  await b.close() })()
