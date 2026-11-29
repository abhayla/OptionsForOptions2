// Lane W4 row 1c (I-200): Adjustment opportunities page with the API STOPPED (real stop), then the API started, then Retry. Stack B 4174, build 3f0c90a00.
const { chromium } = require('playwright'); const { execSync } = require('child_process'); const OUT = '/home/user/OptionsForOptions2/docs/design/next-batch-2026-11-26/screens-w4'; const M = 'http://127.0.0.1:4174'; const W = '/home/user/OptionsForOptions2/tests_browser/r3_plan_walk_4_1129'
const sleep = (ms) => new Promise((r) => setTimeout(r, ms))
;(async () => { const browser = await chromium.launch(); const page = await (await browser.newContext({ viewport: { width: 1366, height: 900 } })).newPage()
  const T = async () => (await page.locator('body').innerText()).replace(/\n+/g, ' | ')
  execSync(`bash ${W}/stop_all.sh api-dev`); console.log('API 8001 stopped')
  await page.goto(M + '/positions/adjustment-opportunities'); await sleep(9000); let t = await T()
  console.log('DOWN: Retry buttons', await page.getByRole('button', { name: /Retry|Try again/ }).count(), '| text:', t.slice(t.indexOf('Adjustment'), t.indexOf('Adjustment') + 500))
  await page.screenshot({ path: `${OUT}/w4-1c-down.jpg`, type: 'jpeg', quality: 55, fullPage: true })
  execSync(`bash ${W}/api_start.sh dev`, { env: { ...process.env } }); await sleep(12000); console.log('API 8001 started')
  await page.getByRole('button', { name: /Retry|Try again/ }).first().click(); await sleep(6000); t = await T()
  console.log('AFTER RETRY: Retry buttons', await page.getByRole('button', { name: /Retry|Try again/ }).count(), '| rows text:', JSON.stringify(t.match(/You dismissed this[^|]*|No adjustment opportunities[^|]*|Showing [^|]*/g)))
  await page.screenshot({ path: `${OUT}/w4-1c-after-retry.jpg`, type: 'jpeg', quality: 55, fullPage: true })
  await browser.close() })()
