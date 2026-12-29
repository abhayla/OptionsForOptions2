// Issue 1003 and issue 960 (independent check F2, F1) in a real browser on the built app: a history revisit adds no leg, and a
// change made while the next page's code is downloading is not lost. The chain rows are assembled as in chain-selection.spec.ts.
import { test, expect, type Page } from '@playwright/test'
import { useQuietLiveSocket } from './support/quiet-live'

useQuietLiveSocket() // the Builder's own live socket stays silent: this proves the REST outcome path

const REPLAY_URL = process.env.REPLAY_URL || 'http://127.0.0.1:4175'
const EXPIRY = '2026-10-13'
const CONTRACTS = [
  { token: 44595, type: 'PE', strike: '22200.00' },
  { token: 44604, type: 'PE', strike: '22400.00' },
  { token: 44624, type: 'CE', strike: '22800.00' },
  { token: 44632, type: 'CE', strike: '23000.00' },
]
const idOf = (token: number) => `NSE_FO:${token}`

async function realCells(page: Page) {
  const res = await page.request.post(`${REPLAY_URL}/api/strategies/planned-entry`, {
    data: { underlying: 'NIFTY', instrument_ids: CONTRACTS.map((c) => idOf(c.token)) },
  })
  expect(res.ok()).toBeTruthy()
  const entries: any[] = (await res.json()).entries
  const cells = new Map<number, any>()
  for (const e of entries) {
    expect(e.planned_entry).not.toBeNull() // the recorded frames price every one of the four
    cells.set(e.exchange_token, {
      instrument_id: idOf(e.exchange_token), ltp: e.planned_entry, bid: null, ask: null, change: null, oi: null, oi_change: null,
      volume: null, health: 'available', at: e.captured_at, permitted: true, unavailable_reason: null,
    })
  }
  return cells
}

async function serveChain(page: Page, cells: Map<number, any>) {
  await page.route('**/api/catalogue/NIFTY/expiries', (r) => r.fulfill({ json: { underlying: 'NIFTY', expiries: [EXPIRY] } }))
  await page.route('**/api/market/chain?*', (r) => r.abort())
  const strikes = [...new Set(CONTRACTS.map((c) => c.strike))].sort()
  const rows = strikes.map((strike) => {
    const side = (type: string) => {
      const c = CONTRACTS.find((x) => x.strike === strike && x.type === type)
      return c ? cells.get(c.token) : null
    }
    return { strike, ce: side('CE'), pe: side('PE') }
  })
  await page.routeWebSocket('**/api/market/chain/live', (ws) => {
    ws.onMessage(() => {
      ws.send(JSON.stringify({
        state: 'LIVE', underlying: 'NIFTY', expiry: EXPIRY, spot: '22600.00', spot_at: [...cells.values()][0].at, spot_health: 'available',
        atm_strike: '22400.00', rows_missing: null, rows, answered_at: [...cells.values()][0].at,
      }))
    })
  })
}

const legs = (page: Page) => page.getByTestId('leg-row')

async function addOneShort(page: Page) {
  await serveChain(page, await realCells(page))
  await page.goto(`${REPLAY_URL}/market/option-chain`)
  await expect(page.getByTestId('chain-row')).toHaveCount(4)
  const row = page.getByTestId('chain-row').filter({ has: page.getByTestId('strike').getByText('22800', { exact: true }) })
  await row.getByTestId('select-ce').check()
  await row.getByTestId('sell-ce').click()
  await page.getByTestId('add-selected').click()
  await expect(legs(page)).toHaveCount(1)
}

test('issue 1003: browser Back then Forward keeps one short', async ({ page }) => {
  await addOneShort(page)
  for (let i = 0; i < 2; i += 1) {
    await page.goBack()
    await expect(page.getByTestId('chain-row')).toHaveCount(4)
    await page.goForward()
    await expect(legs(page)).toHaveCount(1)
  }
  await page.waitForTimeout(500) // the add runs after mount: give a wrong one the time to show
  await expect(legs(page)).toHaveCount(1)
  await expect(page.getByTestId('dup-dialog')).toHaveCount(0)
})

test("issue 960: a leg removed while the chain's code is downloading stays removed", async ({ page }) => {
  await addOneShort(page)
  await page.reload() // a fresh load: the chain page's code is not there yet
  await expect(legs(page)).toHaveCount(1)
  let arrive = () => {}
  const wait = new Promise<void>((resolve) => { arrive = resolve })
  let asked = false
  await page.route('**/assets/OptionChainPage-*.js', async (route) => { asked = true; await wait; await route.continue() })
  await page.evaluate(() => { void (document.querySelector('#app') as any).__vue_app__.config.globalProperties.$router.push('/market/option-chain') })
  await expect.poll(() => asked).toBe(true)
  await page.getByTestId('remove-leg').first().click()
  await expect(legs(page)).toHaveCount(0)
  arrive()
  await expect(page.getByTestId('chain-row')).toHaveCount(4)
  await page.goBack()
  await page.waitForTimeout(500)
  await expect(legs(page)).toHaveCount(0)
})
