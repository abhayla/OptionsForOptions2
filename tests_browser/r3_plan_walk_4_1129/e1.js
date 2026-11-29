// Lane W3: row 55 (three lines under a leg stop) and row 56 (one prices-not-live line), thorough, on 6cb539f11
const { chromium } = require('playwright'); const OUT = '/home/user/OptionsForOptions2/docs/design/next-batch-2026-11-26/screens-w4'; const M = 'http://127.0.0.1:4173'
const sleep = (ms) => new Promise((r) => setTimeout(r, ms)); require('fs').mkdirSync(OUT, { recursive: true })
;(async () => { const browser = await chromium.launch(); const page = await (await browser.newContext({ viewport: { width: 1366, height: 900 } })).newPage()
  const T = async () => (await page.locator('body').innerText()).replace(/\n+/g, ' | ')
  const pats = /left without protection|Max loss now|Max loss then|If this stop fires/i
  await page.goto(M + '/strategy/builder?strategy=1'); await sleep(10000); let t = await T(); console.log('builder #1 whole page, row 55 lines:', JSON.stringify((t.match(/[^|]*(left without protection|Max loss now|Max loss then|If this stop fires)[^|]*/gi) || ['<none>']).slice(0, 4)), '| leg-stop line:', (t.match(/Leg stop on[^|]*/) || ['<none>'])[0].slice(0, 120))
  await page.goto(M + '/positions/current-positions'); await sleep(9000); await page.getByRole('button', { name: /^Paper$/ }).first().click().catch(() => {}); await sleep(2000)
  const n = await page.getByRole('button', { name: /^Stops/ }).count(); for (let i = 0; i < n; i++) { await page.getByRole('button', { name: /^Stops/ }).nth(i).click().catch(() => {}); await sleep(1500) }
  t = await T(); console.log('Positions Paper, all Stops panels open:', JSON.stringify((t.match(/[^|]*(left without protection|Max loss now|Max loss then|If this stop fires)[^|]*/gi) || ['<none>']).slice(0, 4)), '| leg-stop rows:', JSON.stringify((t.match(/Leg stop on[^|]*/g) || []).slice(0, 3)))
  console.log('row 56: line present', /Prices are not live\. Figures are as of/.test(t), '| paused sentences', (t.match(/Paper P&L paused/g) || []).length)
  await page.screenshot({ path: `${OUT}/e1-stops.jpg`, type: 'jpeg', quality: 50, fullPage: true })
  const r = await (await page.request.get(M.replace('4173', '8000') + '/paper/strategies/1/leg-stop-risk')).json().catch(() => null); console.log('API leg-stop-risk #1:', JSON.stringify(r).slice(0, 700))
  await browser.close() })()
