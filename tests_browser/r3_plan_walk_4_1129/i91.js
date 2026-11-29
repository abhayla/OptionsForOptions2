const { launch, shot, body, MAIN } = require('./common')
;(async () => { const { browser, page } = await launch()
 await page.goto(MAIN + '/positions/current-positions?tab=paper'); await page.waitForTimeout(9000)
 await page.getByText('Show closed positions').first().click().catch(() => {}); await page.waitForTimeout(3000)
 const rows = await page.evaluate(() => [...document.querySelectorAll('table')].map(t => ({ head: [...t.querySelectorAll('th')].map(h => h.textContent.trim()).join('|'), rows: [...t.querySelectorAll('tbody tr')].map(r => [...r.children].map(c => c.textContent.trim())) })))
 for (const t of rows) { const empty = t.rows.filter(r => r.some(c => c === '')).length; console.log('table:', t.head.slice(0, 120), '| rows', t.rows.length, '| rows with an EMPTY cell:', empty); if (empty) console.log('   e.g.', JSON.stringify(t.rows.find(r => r.some(c => c === ''))).slice(0, 200)) }
 await shot(page, 'i91-positions-closed'); await browser.close() })()
