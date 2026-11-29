// Lane W4 row 1h D-58: Positions > Paper > a trade's stop form: Above = 0 and a leg stop = 0. Stack A 4173.
const { chromium } = require('playwright'); const OUT = '/home/user/OptionsForOptions2/docs/design/next-batch-2026-11-26/screens-w4'; const M = 'http://127.0.0.1:4173'
const sleep = (ms) => new Promise((r) => setTimeout(r, ms))
;(async () => { const browser = await chromium.launch(); const page = await (await browser.newContext({ viewport: { width: 1366, height: 1000 } })).newPage()
  const T = async () => (await page.locator('body').innerText()).replace(/\n+/g, ' | ')
  await page.goto(M + '/positions/current-positions'); await sleep(9000); await page.getByRole('button', { name: /^Paper$/ }).first().click().catch(() => {}); await sleep(2000)
  const rows = page.locator('input[type=text]'); console.log('text inputs:', await rows.count(), JSON.stringify(await rows.evaluateAll(x => x.map(e => [e.getAttribute('aria-label'), e.placeholder, e.closest('div')?.parentElement?.innerText.replace(/\s+/g, ' ').slice(0, 90)]).slice(0, 5))))
  await rows.nth(0).fill('0'); await sleep(800); let t = await T(); console.log('Above=0 typed:', JSON.stringify(t.match(/[^|]*(cannot be used|0\.05)[^|]*/g)))
  const save = page.getByRole('button', { name: /Save|Set|Add stop|Apply/ }); console.log('save-ish buttons:', await save.count(), JSON.stringify(await save.evaluateAll(x => x.map(e => e.innerText.trim()).slice(0, 6))))
  await save.first().click().catch(() => {}); await sleep(2000); t = await T(); console.log('after pressing:', JSON.stringify(t.match(/[^|]*(cannot be used|0\.05|Not saved)[^|]*/g)))
  await rows.nth(0).fill(''); const leg = page.getByLabel(/^Stop price for NIFTY 8 Dec 24000 PE/).first(); await leg.fill('0'); await sleep(800); t = await T(); console.log('leg stop 0 typed:', JSON.stringify(t.match(/[^|]*(cannot be used|0\.05)[^|]*/g)), '| steps-of text still present:', /steps of 0\.05/.test(t))
  await page.screenshot({ path: `${OUT}/w4-1h-d58-zero.jpg`, type: 'jpeg', quality: 50, fullPage: true })
  await browser.close() })()
