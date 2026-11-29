// Lane W4 row 1i: Positions paused sentence, two ways in (the Paper button; the tab=paper address). Stack A 4173.
const { chromium } = require('playwright'); const M = 'http://127.0.0.1:4173'; const sleep = (ms) => new Promise((r) => setTimeout(r, ms))
;(async () => { const b = await chromium.launch(); const page = await (await b.newContext({ viewport: { width: 1366, height: 1000 } })).newPage()
  const cnt = async (tag) => { const t = (await page.locator('body').innerText()).replace(/\n+/g, ' | '); console.log(tag, '| url', page.url().replace(M, ''), '| "prices not live" sentences:', JSON.stringify(t.match(/Paper P&L paused[^|]*/g)), '| rows "Total P&L | —":', (t.match(/Total P&L \| —/g) || []).length) }
  await page.goto(M + '/positions/current-positions'); await sleep(9000); await cnt('landing')
  await page.getByRole('button', { name: /^Paper$/ }).first().click(); await sleep(2500); await cnt('after Paper button')
  await page.goto(M + '/positions/current-positions?tab=paper'); await sleep(9000); await cnt('tab=paper address')
  await b.close() })()
