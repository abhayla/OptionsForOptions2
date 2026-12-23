// #692 item 1: a Create Strategy card whose "max profit" is only the value with the index at 0 says so. Every /api read is
// answered here (no backend), so this checks the screen alone.
import { test, expect } from '@playwright/test'
import { useQuietLiveSocket } from './support/quiet-live'

useQuietLiveSocket()

const URL_BASE = process.env.PREVIEW_URL || process.env.REPLAY_URL || 'http://127.0.0.1:4175'
const TEMPLATE = { id: 'long_put', name: 'Long Put', description: 'd', level: 'Beginner', views: ['bearish'], objectives: ['directional'],
  legs: [{ action: 'BUY', instrument: 'PE', strike_steps: 0, expiry_slot: 'near', quantity_multiplier: 1 }] }
const CONTRACT = { contract_id: 1, exchange_segment: 'NSE_FO', exchange_token: 1, instrument_type: 'PE', expiry: '2026-10-13',
  strike: '22800.00', lot_size: 65, symbol: 'NIFTY22800PE' }
const SUMMARY = { what_can_i_lose: 'L', what_can_i_make: 'M', where_do_i_start_losing: 'S', max_profit: '1474200.00', max_loss: '7800.00',
  max_profit_display: '+14,74,200', max_loss_display: '−7,800', breakevens_display: ['22,680 (−0.5%)'], max_profit_unlimited: false,
  max_loss_unlimited: false, max_profit_at_zero: true, breakevens: ['22680.00'], lower_be: '22680.00', upper_be: null, risk_boundaries: [] }

test('a max profit reached only at index 0 is labelled on the strategy card', async ({ page }) => {
  await page.route('**/api/**', (r) => {
    const path = new URL(r.request().url()).pathname
    if (path.endsWith('/strategy-templates')) return r.fulfill({ json: { templates: [TEMPLATE] } })
    if (path.endsWith('/catalogue/NIFTY/expiries')) return r.fulfill({ json: { underlying: 'NIFTY', today: '2026-10-10', expiries: ['2026-10-13'] } })
    if (path.endsWith('/catalogue/NIFTY/contracts')) return r.fulfill({ json: { underlying: 'NIFTY', contracts: [CONTRACT] } })
    if (path.endsWith('/market/indices')) return r.fulfill({ json: { state: 'LIVE', indices: [{ underlying: 'NIFTY', value: '22800.00' }] } })
    if (path.endsWith('/strategies/planned-entry')) return r.fulfill({ json: { entries: [{ exchange_segment: 'NSE_FO', exchange_token: 1,
      planned_entry: '120.00', captured_at: '2026-10-13T09:20:00+05:30' }] } })
    if (path.endsWith('/strategies/outcome')) return r.fulfill({ json: { summary: SUMMARY, margin: null } })
    return r.fulfill({ status: 404, json: {} })
  })
  await page.goto(`${URL_BASE}/strategies/create-strategy`)
  await page.getByTestId('path-guided').click()
  await page.locator('[data-testid="objective"][data-key="know"]').click()
  await page.getByTestId('pick-expiry').selectOption('2026-10-13')
  await page.getByTestId('show-strategies').click()
  const card = page.getByTestId('strategy-card')
  await expect(card.getByTestId('card-max-profit-label')).toHaveText('Max profit (if the index falls to 0):')
  await expect(card.getByTestId('card-max-profit')).toHaveText('+14,74,200')
})
