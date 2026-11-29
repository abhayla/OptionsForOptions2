const { launch, shot, body, MAIN } = require('./common')
;(async () => { const { browser, page } = await launch()
 await page.goto(MAIN + (process.argv[2] || '/strategy/execute/1')); await page.waitForTimeout(12000)
 const t = await body(page); console.log(t.slice(0, 700)); console.log('data-phase:', await page.locator('[data-testid=execute-screen]').getAttribute('data-phase').catch(() => 'n/a')); await shot(page, 'exe-probe'); await browser.close() })()
