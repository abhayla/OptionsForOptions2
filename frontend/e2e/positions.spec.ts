// W-111 (REQ-044 AC-3 part 1; ADR-109 (2); ADR-138 (2)): the Positions pages in a real browser. GET /api/positions is
// answered in the browser with the route's own shape (backend/ofo_app/routes/positions.py: strategy groups of
// strategy-linked contracts plus one outside-lots count; its values are the ADR-109 examples: strategy 1 holds 65 of
// NIFTY26O1923650CE, recorded 2026-10-16, lot 65). What is proven here is what the page SHOWS: quantities per strategy,
// the strategy link, "N outside lots - view on Kite", the catalogue message when the read is refused, and no money or
// order control. Keys are exactly the set asserted by tests_app/test_positions_route.py::
// test_adr110_two_strategies_on_one_contract_one_pending_blocks_both, so a renamed route key fails there.
import { test, expect, type Page } from '@playwright/test'
import { KITE_POSITIONS_URL } from '../src/lib/execute.js'

const SYMBOL = 'NIFTY26O1923650CE'
const READ_AT = '2026-10-16T12:21:04+05:30'
// Lane S (ADR-330 (24)): the route's real_pnl object and each row's P&L keys, exactly the keys the route test pins
const REAL_PNL = { value: '0.00', pnl_text: '0.00', state: 'stated', reason: null, source: 'Zerodha', read_at: READ_AT,
  caption: 'Zerodha, as at 12:21:00 IST', excludes_note: null }

// The page's one price notice (ADR-330 (56)) reads GET /api/market/indices. Left to the real API, which has no feed here, it
// said "Prices are not live." in market hours and the closed banner outside them, so what the page showed depended on the
// time of day. The test answers it: a live market, so no notice.
const LIVE_INDICES = { state: 'LIVE', answered_at: READ_AT, last_price_at: READ_AT, market_closed: false, indices: [] }

async function answer(page: Page, strategies: object[], outside: number | null, hasOutside: boolean, blocked: number[] = []) {
  await page.route('**/api/market/indices', (route) => route.fulfill({ json: LIVE_INDICES }))
  await page.route('**/api/positions', (route) => route.fulfill({
    json: { read_at: READ_AT, real_pnl: REAL_PNL, pnl_text: REAL_PNL.pnl_text, strategies, has_outside: hasOutside,
      outside_lots: outside, blocked: blocked.length > 0, blocked_strategy_ids: blocked },
  }))
}
const own = (units: number, zerodha: number) => ({ tradingsymbol: SYMBOL, zerodha_units: zerodha, units, pending: false,
  pending_plans: [], pnl: '0.00', pnl_text: '0.00', pnl_state: 'stated', pnl_reason: null })

for (const path of ['/positions/current-positions', '/positions/strategy-linked-positions']) {
  test(`ADR-138 (2) mixed on ${path}: strategy 1 own 65 (Zerodha 130), "1 outside lot - view on Kite", no money word or button`, async ({ page }) => {
    await answer(page, [{ strategy_id: 1, blocked: false, contracts: [own(65, 130)] }], 1, true)
    await page.goto(path)
    const group = page.getByTestId('position-group')
    await expect(group).toHaveAttribute('data-strategy', '1')
    await expect(page.getByTestId('position-row')).toHaveAttribute('data-symbol', SYMBOL)
    await expect(page.getByTestId('position-own-units')).toHaveText('65')
    await expect(page.getByTestId('position-zerodha')).toHaveText('130')
    await expect(page.getByTestId('position-strategy-link')).toHaveCount(0) // W-121: order path off, no Execute link
    await expect(page.getByTestId('position-strategy-name')).toHaveText('Strategy 1')
    await expect(page.getByTestId('positions-outside')).toHaveText('1 outside lot - view on Kite')
    await expect(page.getByTestId('positions-outside-kite')).toHaveAttribute('href', KITE_POSITIONS_URL)
    // REQ-115 AC-6, ADR-330 (58): this job has no market-data worker, so the trade says it is not being watched. That
    // server sentence names prices, so the money-word check reads the page without that one badge.
    await expect(page.getByTestId('monitoring-badge')).toContainText('Monitoring paused')
    const pageText = await page.getByTestId('positions-page').evaluate((el) => {
      const copy = el.cloneNode(true) as HTMLElement
      copy.querySelectorAll('[data-testid="monitoring-badge"]').forEach((badge) => badge.remove())
      return copy.textContent
    })
    expect(pageText).not.toMatch(/price|margin|₹/i) // Lane S: Zerodha's own P&L is shown now
    // ADR-330 (10): the All / Real / Paper filter and ADR-330 (54): the Plan button of a running trade and the figure that opens its charges breakdown (AfterChargesTap) are the only buttons; none places an order
    await expect(page.getByTestId('positions-page').getByRole('button').filter({ hasNotText: /^(All|Real|Paper|Plan|[-+−\d.,]+)/ })).toHaveCount(0)
  })
}

test('ADR-138 (2): only outside positions show zero rows and the outside count, never the contract', async ({ page }) => {
  await answer(page, [], 1, true)
  await page.goto('/positions/current-positions')
  await expect(page.getByTestId('position-row')).toHaveCount(0)
  await expect(page.getByTestId('positions-outside-count')).toHaveText('1 outside lot')
  await expect(page.getByTestId('positions-page')).not.toContainText(SYMBOL)
  await expect(page.getByTestId('positions-empty')).toHaveCount(0)
})

test('AC-3: the recorded 65 shows no outside line, and Zerodha 0 against own 65 shows the mismatch badge', async ({ page }) => {
  await answer(page, [{ strategy_id: 1, blocked: false, contracts: [own(65, 65)] }], 0, false)
  await page.goto('/positions/strategy-linked-positions')
  await expect(page.getByTestId('position-own-units')).toHaveText('65')
  await expect(page.getByTestId('positions-outside')).toHaveCount(0)
  await page.unroute('**/api/positions')
  await answer(page, [{ strategy_id: 1, blocked: true, contracts: [own(65, 0)] }], 0, false, [1])
  await page.goto('/positions/strategy-linked-positions')
  await expect(page.getByTestId('position-mismatch-badge')).toBeVisible()
  await expect(page.getByTestId('positions-blocked')).toBeVisible()
})

test('AC-3: a refused read shows the catalogue message, not an empty list', async ({ page }) => {
  await page.route('**/api/positions', (route) => route.fulfill({
    status: 409,
    json: { error_class: 'BROKER_AUTHENTICATION', code: 'BROKER_AUTHENTICATION_102',
      what_happened: 'Connect your Zerodha account to continue. We\'ll use your Zerodha account to verify '
        + 'availability, check margin and prepare/execute your strategy.',
      impact: 'Orders cannot be sent to Zerodha.', what_is_blocked: 'Execution of this strategy.',
      next_action: 'Connect your Zerodha account from the account page.', external_text: null },
  }))
  await page.goto('/positions/current-positions')
  await expect(page.getByTestId('positions-page')).toContainText('Connect your Zerodha account to continue.')
  await expect(page.getByTestId('positions-empty')).toHaveCount(0)
  await expect(page.getByTestId('position-row')).toHaveCount(0)
})

test('ADR-110: a contract with an open plan shows waiting for Check, 65 not yet confirmed, no own units, and no Execute link while the order path is off', async ({ page }) => {
  // A browser mock, not the real route. The pending case is unproven end to end through the real route
  // (work/W-111.md next_action).
  await answer(page, [{ strategy_id: 1, blocked: true, contracts: [{ tradingsymbol: SYMBOL, zerodha_units: 65, units: null,
    pending: true, pending_plans: [1], pnl: null, pnl_text: null, pnl_state: 'pending',
    pnl_reason: 'This contract is not yet confirmed, so no P&L is shown.' }] }], 0, false, [1])
  await page.goto('/positions/strategy-linked-positions')
  await expect(page.getByTestId('position-waiting')).toHaveText('Order placed - waiting for Check with Zerodha')
  await expect(page.getByTestId('position-zerodha')).toHaveText('65')
  await expect(page.getByTestId('position-unconfirmed')).toHaveText('not yet confirmed')
  // W-121 (REQ-073 AC-6): this job's API has the order path off, so the strategy is named and no Execute link is offered
  await expect(page.getByTestId('position-strategy-link')).toHaveCount(0)
  await expect(page.getByTestId('positions-blocked-link')).toHaveCount(0)
  await expect(page.getByTestId('position-strategy-name')).toHaveText('Strategy 1')
  await expect(page.getByTestId('position-own-units')).toHaveCount(0)
  await expect(page.getByTestId('positions-outside')).toHaveCount(0)
})
