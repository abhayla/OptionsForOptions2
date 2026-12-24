// REQ-004 AC-1, REQ-149 AC-3 / AC-4: the iron condor journey at 390 x 844. No page is wider than the screen, and every
// button of the journey can be pressed: inside the viewport after a vertical scroll only, with nothing drawn over it.
// A table may scroll inside its own box; the page and the buttons may not depend on a sideways swipe.
// Set-up as screen-positions.spec.ts: the built app on `vite preview` (REPLAY_URL), every /api call answered here.
import { readFileSync } from 'node:fs'
import { resolve } from 'node:path'
import { fileURLToPath } from 'node:url'
import { test, expect, type Page, type Locator, type Route } from '@playwright/test'
import { useQuietLiveSocket } from './support/quiet-live'
import { findClippedElements, describeClipped } from './clipping-check'

useQuietLiveSocket()
test.use({ viewport: { width: 390, height: 844 } })
test.beforeEach(({}, info) => { test.skip(info.project.name !== 'mobile-390', 'one run at 390 px') })

const BASE = process.env.REPLAY_URL || 'http://127.0.0.1:4175'
const HERE = fileURLToPath(new URL('.', import.meta.url))
const fx = (n: string) => JSON.parse(readFileSync(resolve(HERE, '../tests/fixtures', n), 'utf-8'))
const real = fx('outcome-condor.json')
const rec = fx('leg-edit-controls.json')
const DRAFT = { underlying: 'NIFTY', legs: real.legs.map((l: any) => ({ instrument_id: l.instrument_id, action: l.action, lots: l.lots, planned_entry: l.planned_entry, captured_at: l.captured_at })) }
const NOW = '2026-10-08T09:20:09+05:30'
const EXPIRIES = ['2026-10-13', '2026-10-20']

// ---------------------------------------------------------------- fixtures
const pos = (id: number, strike: string, type: string, net: number, avg: string, ltp: string, unb: string) => ({
  contract_id: id, contract_text: `NIFTY 2026-10-13 ${strike} ${type}`, instrument: type, strike, expiry: '2026-10-13', net_quantity: net, lot_size: 65,
  average_text: avg, price_state: 'live', ltp_text: ltp, price_at: NOW, booked_text: '0.00', unbooked_text: unb, total_text: unb,
})
const PAPER = {
  shown_date: '2026-10-08', answered_at: NOW,
  totals: { total_text: '+1,448.50', total_after_text: '+1,400.00', booked_text: '0.00', unbooked_text: '+1,448.50', after_charges_reason: null, charges_text: '48.50', decay_text: '+12.00', totals_as_of: NOW },
  strategies: [{
    position_kind: 'paper', position_kind_text: null, strategy_id: 171, name: 'Short Iron Condor', underlying: 'NIFTY', state: 'LIVE', status_word: 'Running',
    open_count: 4, position_count: 4, total_text: '+1,448.50', total_after_text: '+1,400.00', booked_text: '0.00', unbooked_text: '+1,448.50',
    charges_text: '48.50', after_charges_reason: null,
    positions: [
      pos(1001, '22200', 'PE', 65, '24.60', '20.00', '-299.00'), pos(1002, '22400', 'PE', -65, '61.50', '50.00', '+747.50'),
      pos(1003, '22800', 'CE', -65, '161.50', '150.00', '+747.50'), pos(1004, '23000', 'CE', 65, '74.60', '70.00', '-299.00'),
    ],
  }],
}
const LABELS = {
  title: "When tracking starts: this strategy's plan", playbook: 'Playbook', target: 'Target', stop: 'Stop', max_adjustments: 'Max adjustments',
  time_exit: 'Time exit', time_exit_on: 'Time exit date (blank = expiry day)', customise: 'Customise triggers', use_as_is: 'Use playbook as is', save: 'Save plan', close: 'Close',
  plan_entry: 'Plan', edit: 'Edit plan', no_plan: 'No plan: nothing is watched for this strategy', set_plan: 'Set plan', hour: 'Hour', minute: 'Minute',
}
const PLAN = {
  strategy_id: 171, type: 'ic', type_name: 'Iron condor', generic: false, generic_text: null, plan: null, labels: LABELS,
  playbooks: [{ id: 1, name: 'Iron condor (system)', type: 'ic', type_name: 'Iron condor', is_system: true, draft: false, active: true }],
  prefill: { playbook_id: 1, target: '50', stop: '50', max_adjustments: 2, time_exit: null, target_words: '50 % of max profit', stop_words: '50 % of max loss or 2x the credit received, whichever comes first' },
}
const TEMPLATE = (id: string, name: string, view: string) => ({ id, name, views: [view], legs: [], expiries_needed: 1 })

async function stub(page: Page) {
  await page.route(/\/api\//, async (route: Route) => {
    const req = route.request()
    const u = new URL(req.url())
    const p = u.pathname.replace(/^\/api/, '')
    const get = req.method() === 'GET'
    const json = (j: unknown, status = 200) => route.fulfill({ status, json: j as object })
    if (p === '/strategies/outcome') {
      const body = req.postDataJSON()
      return json({ ...real, seq: body.seq })
    }
    if (p === '/strategies/leg-edit') {
      const body = req.postDataJSON()
      return json({
        legs: body.legs.map((l: any, i: number) => {
          const known = real.legs.find((r: any) => r.instrument_id === l.instrument_id)
          const token = Number(String(l.instrument_id).split(':')[1])
          return { ...known, ...l, contract_id: token, lot_size: 65, days_to_expiry: 5, strike: known.strike, price_source: 'captured', hedge: i === 0 || i === 3, block: null }
        }),
        shape: null, shape_name: 'Short Iron Condor', outcome: null, controls: rec.read.controls, control_reasons: rec.read.control_reasons, shift_total: rec.read.shift_total,
      })
    }
    if (p === '/features') return json({ held: ['platform_strikes'], order_path: 'off' })
    if (p === '/strategy-templates') return json({ templates: [TEMPLATE('buy_call', 'Buy Call', 'bullish'), TEMPLATE('bull_put_spread', 'Bull Put Spread', 'bullish'), TEMPLATE('iron_condor', 'Iron Condor', 'range-bound')] })
    if (/^\/catalogue\/NIFTY\/expiries$/.test(p)) return json({ underlying: 'NIFTY', expiries: EXPIRIES, expiry_days: EXPIRIES.map((expiry, i) => ({ expiry, days: 5 + 7 * i })), today: '2026-10-08' })
    if (p === '/market/indices') return json({ state: 'LIVE', answered_at: NOW, indices: [{ underlying: 'NIFTY', instrument_id: null, value: '22533.25', at: NOW, health: 'available' }] })
    if (p === '/market/exit-state') return json({ closed: false })
    if (p === '/settings') return json({ groups: [{ settings: [{ key: 'limits.multiplier_max', value: '50' }, { key: 'limits.max_lots', value: '10' }, { key: 'limits.lot_choices', value: '3' }, { key: 'limits.chain_strikes_each_side', value: '6' }] }] })
    if (p === '/strategies') return json({ strategies: [] })
    if (get && p === '/positions') return json({ read_at: NOW, has_outside: false, outside_lots: 0, blocked: false, blocked_strategy_ids: [], strategies: [] })
    if (get && p === '/broker/status') return json({ account_connection: { state: 'connected' } })
    if (get && p === '/paper/strategies') return json(PAPER)
    if (get && /\/adjustment-plan$/.test(p)) return json(PLAN)
    if (get && /\/exit-risk$/.test(p)) return json({ state: 'no' })
    if (get && /\/armed-exits$/.test(p)) return json({ lines: [], armed: [] })
    if (get && /\/triggers$/.test(p)) return json({ triggers: [] })
    if (get && p === '/alerts/active') return json({ count: 1, alerts: [{ id: 1, strategy_id: 171, strategy_name: 'Short Iron Condor', kind: 'stop_fired', text: 'NIFTY moved above the level you set at 22,800.00.', fired_line: 'Fired at 09:20', answers: [{ code: 'understood', label: 'Understood' }] }] })
    if (get && p === '/paper/alerts') return json({ unread: 0, alerts: [] })
    if (get && p === '/paper/alerts/records') return json({ records: [] })
    if (get && p === '/adjustment-opportunities') return json({ groups: [] })
    return json({}, 503) // anything these pages do not need: a plain failure, never a proxy hang
  })
}

// ---------------------------------------------------------------- the two checks (soft: one run names every fault it finds)
async function fits(page: Page, where: string) {
  const scroll = await page.evaluate(() => document.documentElement.scrollWidth)
  expect.soft(scroll, `${where}: the page is ${scroll} px wide on a 390 px screen`).toBeLessThanOrEqual(390)
  const bad = await findClippedElements(page)
  expect.soft(bad, describeClipped(where, 390, bad)).toEqual([])
}

/** Vertical scroll only: inside the viewport, its own text not cut, and nothing drawn over its middle or its edges. */
async function pressable(target: Locator, where: string) {
  await expect(target, `${where}: not visible`).toBeVisible()
  const problem = await target.evaluate((el) => {
    el.scrollIntoView({ block: 'center', inline: 'nearest' })
    for (let n = el.parentElement; n; n = n.parentElement) n.scrollLeft = 0 // no sideways swipe is allowed to bring it in
    const r = el.getBoundingClientRect()
    if (r.left < -0.5 || r.right > window.innerWidth + 0.5) return `outside the screen sideways (${Math.round(r.left)}..${Math.round(r.right)})`
    if (r.top < -0.5 || r.bottom > window.innerHeight + 0.5) return `outside the screen up or down (${Math.round(r.top)}..${Math.round(r.bottom)})`
    // its own words stay inside it (a label wrapped onto more lines than the control is tall is cut)
    const walk = document.createTreeWalker(el, NodeFilter.SHOW_TEXT)
    for (let t = walk.nextNode(); t; t = walk.nextNode()) {
      const host = t.parentElement!
      if (!t.textContent!.trim() || host.closest('.sr-only, option, select') || getComputedStyle(host).position === 'absolute') continue
      const range = document.createRange()
      range.selectNodeContents(t)
      for (const w of range.getClientRects()) {
        if (w.left < r.left - 1 || w.right > r.right + 1 || w.top < r.top - 1 || w.bottom > r.bottom + 1) return `its words "${t.textContent!.trim()}" run outside it`
      }
    }
    const xs = [r.left + 3, r.left + r.width / 2, r.right - 3]
    for (const x of xs) {
      const top = document.elementFromPoint(x, r.top + r.height / 2)
      if (!top || !(el === top || el.contains(top))) return `covered at x=${Math.round(x)} by ${top?.getAttribute('data-testid') ?? top?.tagName}`
    }
    return null
  })
  expect.soft(problem, `${where}: ${problem}`).toBeNull()
}
const all = async (loc: Locator, where: string) => {
  const n = await loc.count()
  expect(n, `${where}: none found`).toBeGreaterThan(0)
  for (let i = 0; i < n; i++) await pressable(loc.nth(i), `${where} #${i + 1}`)
}
/** Two parts of one control never sit on each other (the words of a stepper under its buttons; the H over a strike). */
async function apart(a: Locator, b: Locator, where: string) {
  const [x, y] = [await a.boundingBox(), await b.boundingBox()]
  expect(x && y, `${where}: not drawn`).toBeTruthy()
  const overlap = x!.x < y!.x + y!.width - 0.5 && y!.x < x!.x + x!.width - 0.5 && x!.y < y!.y + y!.height - 0.5 && y!.y < x!.y + x!.height - 0.5
  expect.soft(overlap, `${where}: ${JSON.stringify(x)} overlaps ${JSON.stringify(y)}`).toBe(false)
}
/** The words as drawn (their own box, not the box of the element that holds them) stay inside the control. */
async function inkInside(inner: Locator, outer: Locator, where: string) {
  const handle = await outer.elementHandle()
  const inside = await inner.evaluate((el, o) => {
    const range = document.createRange()
    range.selectNodeContents(el)
    const t = range.getBoundingClientRect()
    const b = (o as Element).getBoundingClientRect()
    return t.left >= b.left - 0.5 && t.right <= b.right + 0.5
  }, handle)
  expect.soft(inside, `${where}: its words run outside their box`).toBe(true)
}

const openBuilder = async (page: Page) => {
  await page.goto(`${BASE}/strategy/builder?draft=${encodeURIComponent(JSON.stringify(DRAFT))}`)
  await expect(page.getByTestId('leg-row')).toHaveCount(4)
  await expect(page.getByTestId('strategy-builder')).toHaveAttribute('data-state', 'computed')
}

// ---------------------------------------------------------------- the journey
test.beforeEach(async ({ page }) => { await stub(page) })

test('every section of the top menu can be pressed without a sideways swipe', async ({ page }) => {
  await page.goto(`${BASE}/positions/current-positions`)
  for (const key of ['home', 'strategies', 'positions', 'market', 'alerts', 'learn']) {
    await pressable(page.getByTestId(`nav-${key}`), `menu ${key}`)
    await pressable(page.getByTestId(`nav-menu-toggle-${key}`), `menu arrow ${key}`)
  }
  await pressable(page.getByTestId('alerts-bell'), 'the bell')
  await pressable(page.getByTestId('avatar-menu'), 'the account button')
  await page.getByTestId('nav-menu-toggle-learn').click()
  await fits(page, 'the Learn menu open')
  await all(page.getByTestId('nav-menu-item'), 'Learn menu item')
})

test('builder with four legs: page, legs, strike controls, chart tabs, save and add-to-paper dialogs', async ({ page }) => {
  await openBuilder(page)
  await fits(page, 'builder')
  for (const id of ['strike-minus', 'strike-plus', 'edit-leg', 'leg-tick']) await all(page.getByTestId(id), id)
  for (const id of ['clear-all-legs', 'reset-prices', 'save-draft', 'add-to-paper', 'more-menu']) await pressable(page.getByTestId(id), id)
  for (const id of ['shift', 'width', 'hedge']) {
    const value = page.getByTestId(`${id}-value`)
    const word = value.locator('span').first()
    await inkInside(word, value, `the ${id} word`)
    await apart(value, page.getByTestId(`${id}-minus`), `${id} and its - button`)
    await apart(value, page.getByTestId(`${id}-plus`), `${id} and its + button`)
  }
  await expect(page.getByTestId('hedge-mark')).toHaveCount(2)
  for (const i of [0, 3]) {
    const row = page.getByTestId('leg-row').nth(i)
    await apart(row.getByTestId('hedge-mark'), row.getByTestId('leg-strike'), `leg ${i + 1}: the H badge and the strike`)
  }
  const tabs = page.getByRole('tablist', { name: 'Chart views' }).getByRole('tab')
  await all(tabs, 'chart tab')
  await all(page.getByTestId('tab-graph'), 'payoff graph sub-tab')

  await page.getByTestId('save-draft').click()
  await expect(page.getByTestId('name-form')).toBeVisible()
  await fits(page, 'save dialog')
  for (const id of ['name-input', 'name-cancel', 'name-confirm']) await pressable(page.getByTestId(id), `save dialog ${id}`)
  await page.getByTestId('name-cancel').click()

  await page.getByTestId('add-to-paper').click()
  await expect(page.getByTestId('name-form')).toBeVisible()
  await fits(page, 'add-to-paper dialog')
  for (const id of ['name-input', 'name-cancel', 'name-confirm']) await pressable(page.getByTestId(id), `add-to-paper dialog ${id}`)
})

test('option chain and ready-made / create strategy', async ({ page }) => {
  await page.goto(`${BASE}/market/option-chain`)
  await expect(page.getByTestId('page-title')).toBeVisible()
  await fits(page, 'option chain')

  await page.goto(`${BASE}/strategies/create-strategy`)
  await expect(page.getByTestId('create-strategy')).toBeVisible()
  await fits(page, 'create strategy')
  await all(page.locator('[data-testid^="path-"]'), 'create strategy path')

  await page.goto(`${BASE}/strategy/builder`)
  await expect(page.getByTestId('ready-made')).toBeVisible()
  await fits(page, 'ready-made')
  await all(page.locator('[data-testid^="rm-group-"]'), 'ready-made group')
  await all(page.locator('[data-testid^="rm-template-"]'), 'ready-made shape')
})

test('current positions: the buttons of a running trade, its Plan and Stops dialogs and the exit dialog', async ({ page }) => {
  await page.goto(`${BASE}/positions/current-positions`)
  await expect(page.getByTestId('paper-group')).toHaveCount(1)
  await fits(page, 'current positions')
  await pressable(page.getByTestId('paper-open-builder'), 'Open in Builder')
  await pressable(page.getByTestId('paper-add-orders'), 'Add orders')
  await pressable(page.getByTestId('plan-open-paper-171'), 'Plan')
  await pressable(page.getByTestId('stops-open-171'), 'Stops')
  await pressable(page.getByTestId('exit-selected-171'), 'Exit')

  await page.getByTestId('plan-open-paper-171').click()
  await expect(page.getByTestId('plan-sheet')).toBeVisible()
  await fits(page, 'plan dialog')
  await all(page.getByRole('dialog').locator('button:visible, select:visible, input:visible'), 'plan dialog control')
  await page.keyboard.press('Escape')
  await expect(page.getByRole('dialog')).toHaveCount(0)

  await page.getByTestId('stops-open-171').click()
  const stops = page.getByTestId('paper-stops')
  await expect(stops).toBeVisible()
  await fits(page, 'stops')
  await all(stops.locator('button:visible, select:visible, input:visible'), 'stops control')

  await page.getByTestId('select-leg-171-1001').check()
  await page.getByTestId('exit-selected-171').click()
  await expect(page.getByRole('dialog')).toBeVisible()
  await fits(page, 'exit dialog')
  await all(page.getByRole('dialog').locator('button:visible'), 'exit dialog button')
})

test('alerts and orders', async ({ page }) => {
  await page.goto(`${BASE}/alerts/active`)
  await expect(page.getByTestId('alerts-attention')).toBeVisible()
  await fits(page, 'alerts')
  await all(page.getByTestId('app-content').locator('button:visible'), 'alerts button')

  await page.goto(`${BASE}/orders`)
  await expect(page.getByTestId('page-title')).toBeVisible()
  await fits(page, 'orders')
})
