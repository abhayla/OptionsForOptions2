// Browser history while "Leave the builder?" is open (issue 960, comments of 24 Dec): the address and the screen always agree,
// a newer navigation wins and the older question never acts late. Real Chromium only: the order and timing of popstate matter.
import { test, expect, type Page } from '@playwright/test'
import { useQuietLiveSocket } from './support/quiet-live'

useQuietLiveSocket()

const REPLAY_URL = process.env.REPLAY_URL || 'http://127.0.0.1:4175'
const EXPIRY = '2026-10-13'
const CE = 'NSE_FO:44624'

async function serveChain(page: Page) {
  const res = await page.request.post(`${REPLAY_URL}/api/strategies/planned-entry`, { data: { underlying: 'NIFTY', instrument_ids: [CE] } })
  expect(res.ok()).toBeTruthy()
  const e = (await res.json()).entries[0]
  const cell = {
    instrument_id: CE, ltp: e.planned_entry, bid: null, ask: null, change: null, oi: null, oi_change: null,
    volume: null, health: 'available', at: e.captured_at, permitted: true, unavailable_reason: null,
  }
  await page.route('**/api/catalogue/NIFTY/expiries', (r) => r.fulfill({ json: { underlying: 'NIFTY', expiries: [EXPIRY] } }))
  await page.route('**/api/market/chain?*', (r) => r.abort())
  await page.routeWebSocket('**/api/market/chain/live', (ws) => {
    ws.onMessage(() => {
      ws.send(JSON.stringify({
        state: 'LIVE', underlying: 'NIFTY', expiry: EXPIRY, spot: '22600.00', spot_at: e.captured_at, spot_health: 'available',
        atm_strike: '22800.00', rows_missing: null, rows: [{ strike: '22800.00', ce: cell, pe: null }], answered_at: e.captured_at,
      }))
    })
  })
}

const go = (page: Page, path: string) =>
  page.evaluate((p) => (document.querySelector('#app') as any).__vue_app__.config.globalProperties.$router.push(p).then(() => {}), path)
const back = (page: Page) => page.evaluate(() => history.back())
const forward = (page: Page) => page.evaluate(() => history.forward())
// waits until the history has been still for 30 frames: a late move by an older question would land within them
const settle = (page: Page) => page.evaluate(() => new Promise<void>((resolve) => {
  let still = 0
  addEventListener('popstate', () => { still = 0 })
  const tick = () => { if (++still > 30) resolve(); else requestAnimationFrame(tick) }
  requestAnimationFrame(tick)
}))
const question = (page: Page) => page.getByTestId('leave-dialog')

/** history: home, alerts, positions, builder (one unsaved leg, added from the chain through the app). */
async function builderWithOneLeg(page: Page) {
  await serveChain(page)
  await page.goto(`${REPLAY_URL}/home/overview`)
  await go(page, '/alerts/active')
  await go(page, '/positions')
  await go(page, '/strategy/builder')
  await go(page, '/market/option-chain')
  await page.getByTestId('chain-row').getByTestId('select-ce').check()
  await page.getByTestId('chain-row').getByTestId('sell-ce').click()
  await page.getByTestId('add-selected').click()
  await expect(page.getByTestId('leg-row')).toHaveCount(1)
}

async function expectAt(page: Page, path: RegExp, legCount: number) {
  await settle(page)
  await expect(page).toHaveURL(path)
  await expect(page.getByTestId('chain-row')).toHaveCount(path.source.includes('option-chain') ? 1 : 0)
  await expect(page.getByTestId('leg-row')).toHaveCount(legCount)
}

async function backToTheQuestion(page: Page) {
  await back(page) // builder (added) -> chain
  await expect(page.getByTestId('chain-row')).toHaveCount(1)
  await back(page) // chain -> builder
  await expect(page.getByTestId('leg-row')).toHaveCount(1)
  await back(page) // builder -> positions: asks
  await expect(question(page)).toBeVisible()
}

test('Forward twice without answering: the Option Chain is shown and addressed, and stays', async ({ page }) => {
  await builderWithOneLeg(page)
  await backToTheQuestion(page)
  await forward(page)
  await settle(page)
  await forward(page)
  await expectAt(page, /option-chain/, 0)
  await expect(question(page)).toHaveCount(0)
})

test('Back, then Forward once: the question goes and the builder is addressed; the next Back asks again', async ({ page }) => {
  await builderWithOneLeg(page)
  await backToTheQuestion(page)
  await forward(page)
  await expectAt(page, /strategy\/builder/, 1)
  await expect(question(page)).toHaveCount(0)
  await back(page)
  await expect(question(page)).toBeVisible()
  await page.getByTestId('leave-stay').click()
  await expectAt(page, /strategy\/builder/, 1)
})

test('Back twice, then Stay: the address is the builder again', async ({ page }) => {
  await builderWithOneLeg(page)
  await backToTheQuestion(page)
  await back(page) // a second Back while the question is open
  await settle(page)
  await expect(question(page)).toBeVisible()
  await page.getByTestId('leave-stay').click()
  await expectAt(page, /strategy\/builder/, 1)
})

test('Back twice, then Leave: the page two back is shown and addressed', async ({ page }) => {
  await builderWithOneLeg(page)
  await backToTheQuestion(page)
  await back(page)
  await settle(page)
  await page.getByTestId('leave-leave').click()
  await expectAt(page, /alerts\/active/, 0)
})
