// Lane W4 rows 1b and 1i: stored-close money with its date on each paper page, Home total against the rows. Stack A 4173, build 3f0c90a00.
const { chromium } = require('playwright'); const OUT = '/home/user/OptionsForOptions2/docs/design/next-batch-2026-11-26/screens-w4'; const M = 'http://127.0.0.1:4173'
const sleep = (ms) => new Promise((r) => setTimeout(r, ms))
;(async () => { const browser = await chromium.launch(); const page = await (await browser.newContext({ viewport: { width: 1366, height: 900 } })).newPage()
  const hits = {}; page.on('response', async (r) => { const u = r.url(); if (/overview|paper\/(book|summary|strategies)/.test(u) && r.status() === 200 && !/ws/.test(u)) { try { hits[u.replace(M, '')] = (await r.text()).slice(0, 3500) } catch (e) {} } })
  const T = async () => (await page.locator('body').innerText()).replace(/\n+/g, ' | ')
  await page.goto(M + '/home/overview'); await sleep(10000); let t = await T()
  const i = t.indexOf('Total P&L'); console.log('HOME around Total P&L:', t.slice(Math.max(0, i - 120), i + 520))
  console.log('HOME paused sentences:', JSON.stringify(t.match(/Paper P&L paused[^|]*/g)))
  await page.screenshot({ path: `${OUT}/w4-1b-home.jpg`, type: 'jpeg', quality: 55, fullPage: true })
  for (const k of Object.keys(hits)) if (/overview/.test(k)) console.log('API', k, hits[k].slice(0, 1800))
  await browser.close() })()
