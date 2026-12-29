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

// A Back that is still waiting (for an edit's reply, or for the answer to the question) has already moved the address. When a
// link press replaces it and is then refused, the address must come back to the page on screen.
const REFUSED = { status: 422, json: { detail: 'That multiplier is refused for a test reason.' } }

/** On the builder entry whose Back is Positions, with a multiplier edit held until the test answers it. */
async function builderWithAWaitingEdit(page: Page) {
  let answer: ((accept: boolean) => Promise<void>) | null = null
  await page.route('**/api/strategies/leg-edit', (route) => {
    const body = route.request().postDataJSON()
    if (body.edit.control !== 'multiplier') return route.fulfill(REFUSED)
    const legs = body.legs.map((l: any) => ({
      ...l, contract_id: 1, lot_size: 65, lots: l.base_lots * 2, quantity: l.base_lots * 130, included: true, price_source: 'captured',
      hedge: false, instrument: 'CE', strike: '22800.00', expiry: EXPIRY,
    }))
    answer = (accept) => route.fulfill(accept ? { json: { seq: body.seq, legs, outcome: null, shape_name: null } } : REFUSED)
  })
  await builderWithOneLeg(page)
  await back(page) // builder (added) -> chain
  await expect(page.getByTestId('chain-row')).toHaveCount(1)
  await back(page) // chain -> builder
  await expect(page.getByTestId('leg-row')).toHaveCount(1)
  await page.getByTestId('multiplier').selectOption({ index: 1 })
  await expect.poll(() => answer !== null).toBeTruthy()
  return (accept: boolean) => answer!(accept)
}

async function backThenLink(page: Page) {
  await back(page) // builder -> positions: waits for the edit
  await expect(page).toHaveURL(/positions/)
  await page.getByTestId('alerts-bell').click()
  await settle(page)
}

test('Back, then a link, while an edit waits; the edit is refused: the builder is shown and addressed', async ({ page }) => {
  const answer = await builderWithAWaitingEdit(page)
  await backThenLink(page)
  await answer(false)
  await expectAt(page, /strategy\/builder/, 1)
  await expect(question(page)).toHaveCount(0)
})

test('Back, then a link, while an edit waits; accepted, then Stay: the builder is addressed', async ({ page }) => {
  const answer = await builderWithAWaitingEdit(page)
  await backThenLink(page)
  await answer(true)
  await expect(question(page)).toBeVisible()
  await page.getByTestId('leave-stay').click()
  await expectAt(page, /strategy\/builder/, 1)
})

test('Back, then a link, while an edit waits; accepted, then Leave: the link’s page is shown and addressed', async ({ page }) => {
  const answer = await builderWithAWaitingEdit(page)
  await backThenLink(page)
  await answer(true)
  await page.getByTestId('leave-leave').click()
  await expectAt(page, /alerts\/active/, 0)
})

test('Back, then the builder’s own link, while an edit waits: the builder is addressed and nothing is asked', async ({ page }) => {
  const answer = await builderWithAWaitingEdit(page)
  await back(page)
  await expect(page).toHaveURL(/positions/)
  await go(page, '/strategy/builder')
  await expectAt(page, /strategy\/builder/, 1)
  await answer(true)
  await expectAt(page, /strategy\/builder/, 1)
  await expect(question(page)).toHaveCount(0)
})

test('Back asks, then a link, then Stay: the address is the builder again', async ({ page }) => {
  await builderWithOneLeg(page)
  await backToTheQuestion(page)
  // the dialog covers the page's links: the same router push a link makes, not awaited (it ends only when the question is answered)
  await page.evaluate(() => { (document.querySelector('#app') as any).__vue_app__.config.globalProperties.$router.push('/alerts/active') })
  await expect(question(page)).toBeVisible()
  await page.getByTestId('leave-stay').click()
  await expectAt(page, /strategy\/builder/, 1)
})
