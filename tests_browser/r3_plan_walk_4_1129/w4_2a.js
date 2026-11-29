// Lane W4 item 2a: W-07 rows 54, 49, 59, 60, 57 re-walked on 3f0c90a00 (wave 3 touched PaperStrategies, PaperConfirmDialog, StrategyBuilderPage). Stack A 4173.
const { chromium } = require('playwright'); const OUT = '/home/user/OptionsForOptions2/docs/design/next-batch-2026-11-26/screens-w4'; const M = 'http://127.0.0.1:4173'
const sleep = (ms) => new Promise((r) => setTimeout(r, ms))
;(async () => { const browser = await chromium.launch(); const page = await (await browser.newContext({ viewport: { width: 1366, height: 900 } })).newPage()
  const T = async () => (await page.locator('body').innerText()).replace(/\n+/g, ' | ')
  const sc = (n) => page.screenshot({ path: `${OUT}/w4-2a-${n}.jpg`, type: 'jpeg', quality: 45 })
  // 54
  await page.goto(M + '/positions/current-positions'); await sleep(9000); await page.getByRole('button', { name: /^Paper$/ }).first().click().catch(() => {}); await sleep(2000)
  const names = await page.getByRole('button').evaluateAll(x => x.map(e => e.innerText.trim().replace(/\s+/g, ' ')).filter(s => /^(Plan|Stops|Exit)/.test(s))); console.log('row 54 buttons in page order:', JSON.stringify(names))
  const plans = page.getByRole('button', { name: /^Plan$/ }); console.log('   Plan buttons:', await plans.count()); await plans.first().click(); await sleep(3500); console.log('   after Plan click: url', page.url().replace(M, ''), '| dialog:', (await page.getByRole('dialog').first().innerText().catch(() => '<no dialog>')).replace(/\s+/g, ' ').slice(0, 260)); await sc('r54-plan')
  // 57
  await page.goto(M + '/strategy/builder?strategy=4'); await sleep(9000); let t = await T(); console.log('row 57 closed sentence:', JSON.stringify(t.match(/This trade is closed[^|]*/g)), '| Plan line:', JSON.stringify(t.match(/[^|]*Plan:[^|]*/g)), '| "No plan" lines:', JSON.stringify(t.match(/No plan[^|]*/g)), '| Plan watch box present:', /Plan watch/.test(t), '| Add/Edit present:', /Add\/Edit/.test(t)); await sc('r57-closed')
  // 49, 59, 60
  await page.goto(M + '/strategy/builder?strategy=1'); await sleep(9000); await page.getByLabel('Change expiry of leg 1').selectOption({ index: 1 }); await sleep(3000); t = await T()
  const ex = page.getByRole('button', { name: /^Exit$/ }); console.log('row 49 Exit buttons:', JSON.stringify(await ex.evaluateAll(x => x.map(e => `${e.disabled ? 'disabled' : 'enabled'}:${e.title || ''}`))), '| pending text:', JSON.stringify(t.match(/[^|]*pending change[^|]*/g)?.slice(0, 2))); await sc('r49-staged')
  const pend = () => T().then(x => x.match(/\d+ pending changes?/)?.[0] ?? '<none>'); console.log('row 59 before Exit all:', await pend())
  await page.getByRole('button', { name: /^Exit all$/ }).first().click(); await sleep(2500); console.log('   Exit all dialog:', (await page.getByRole('dialog').first().innerText().catch(() => '<no dialog>')).replace(/\s+/g, ' ').slice(0, 700)); await sc('r59-exitall')
  await page.getByRole('button', { name: /^Cancel$/ }).first().click(); await sleep(2000); t = await T(); console.log('   after Cancel: pending:', await pend(), '| expiry select of leg 1 value:', await page.getByLabel('Change expiry of leg 1').inputValue().catch(() => '?'), '| change-waiting text:', JSON.stringify(t.match(/[^|]*change waiting[^|]*/g)?.slice(0, 1))); await sc('r59-after-cancel')
  await ex.nth(1).click(); await sleep(2500); console.log('row 60 leg Exit dialog (market closed):', (await page.getByRole('dialog').first().innerText().catch(() => '<no dialog>')).replace(/\s+/g, ' ').slice(0, 600), '| Confirm disabled:', await page.getByRole('dialog').getByRole('button', { name: /Confirm/ }).first().isDisabled().catch(() => '?')); await sc('r60-exit')
  await browser.close() })()
