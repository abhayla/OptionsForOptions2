// Lane W3: W-07 row 55 / W-20: type a leg stop in the Stops form; the three lines the server sends (ADR-330 (55)). 6cb539f11
const { chromium } = require('playwright'); const OUT = '/home/user/OptionsForOptions2/docs/design/next-batch-2026-11-26/screens-w4'; const M = 'http://127.0.0.1:4173'
const sleep = (ms) => new Promise((r) => setTimeout(r, ms))
;(async () => { const browser = await chromium.launch(); const page = await (await browser.newContext({ viewport: { width: 1536, height: 900 } })).newPage()
  const T = async () => (await page.locator('body').innerText()).replace(/\n+/g, ' | ')
  await page.goto(M + '/positions/current-positions'); await sleep(9000); await page.getByRole('button', { name: /^Paper$/ }).first().click().catch(() => {}); await sleep(2000)
  const card = page.locator('div', { hasText: 'TC Condor Running 1' }).filter({ has: page.getByRole('button', { name: /^Stops/ }) }).last(); await card.getByRole('button', { name: /^Stops/ }).first().click(); await sleep(2500)
  const inputs = card.getByPlaceholder('Stop price'); console.log('inputs in card', await inputs.count())
  for (const [i, name] of [[0, '24000 PE (bought)'], [1, '24100 PE (sold)'], [3, '24400 CE (bought)']]) {
    for (let k = 0; k < 4; k++) await inputs.nth(k).fill('').catch(() => {})
    await inputs.nth(i).fill(i === 1 ? '200' : '5'); await sleep(3000); const t = (await card.innerText()).replace(/\s+/g, ' ')
    console.log(`stop typed on ${name}:`, JSON.stringify((t.match(/[^.]*(left without protection|Max loss now|Max loss then|If this stop fires)[^.]*\./gi) || ['<none>']).slice(0, 5)))
  }
  await page.screenshot({ path: `${OUT}/e2-after.jpg`, type: 'jpeg', quality: 50, fullPage: true })
  await browser.close() })()
