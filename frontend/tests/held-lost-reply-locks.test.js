// A HELD position keeps its own book (ADR-292 (4)), so a stored exit or roll DOES move its legs: a lost reply takes the lock path a paper
// trade takes (the re-read of the legs decides), never the shortcut of a real position with no book (ADR-016..019). Without the lock, 2 of
// 4 lots stored but unanswered, then a retry of 1 lot, got a new request key and booked too. Positions, the Alerts door and the builder.
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import { createMemoryHistory, createRouter } from 'vue-router'
import LIST from './fixtures/paper-strategies.json'
import REAL from './fixtures/paper-book-63.json'
import { legacy } from './_paperList'

const calls = []
let answers = {}
vi.mock('@/services/api', async (importActual) => {
  const actual = await importActual()
  const respond = (method, url, body) => {
    calls.push({ method, url, body })
    const a = answers[`${method} ${url}`] ?? legacy(answers, method, url)
    if (a === undefined && url === '/market/exit-state') return Promise.resolve({ data: { closed: false, sentence: null, next_open_at: null } })
    if (a === undefined || a === null) return Promise.reject({ message: 'no answer', parts: null, status: null })
    return typeof a === 'function' ? a(body) : Promise.resolve({ data: a })
  }
  return { ...actual, default: { get: (u) => respond('GET', u), post: (u, b) => respond('POST', u, b), put: (u, b) => respond('PUT', u, b), patch: (u, b) => respond('PATCH', u, b), delete: (u) => respond('DELETE', u) } }
})
import PaperStrategies from '@/components/strategy/PaperStrategies.vue'
import PaperConfirmDialog from '@/components/strategy/PaperConfirmDialog.vue'
import StrategyBuilderPage from '@/pages/StrategyBuilderPage.vue'
import { resetActiveAlerts } from '@/lib/paperAlerts'
import { exitLockFor, resetExitLocks } from '@/lib/unknownLocks'

const HELD = { source: 'held_elsewhere', entry_at: '2026-11-20T04:00:00Z', broker: null, rules_start_at: null }
const lost = () => Promise.reject({ message: 'x', status: 503, parts: null })
const stored = () => Promise.resolve({ data: { orders: [] } })
const mounted = []
const q = (w, id) => w.find(`[data-testid="${id}"]`)

beforeEach(() => { vi.useFakeTimers(); calls.length = 0; resetActiveAlerts(); resetExitLocks(); globalThis.localStorage?.clear(); globalThis.sessionStorage?.clear() })
afterEach(() => { mounted.splice(0).forEach((w) => w.unmount()); vi.useRealTimers(); document.body.innerHTML = '' })

async function fill(w, lots) { // `lots` on the first row (the Alerts door lists every open leg; its other rows keep their lots)
  const row = w.findAll('[data-testid="paper-order"]').find((r) => r.text().includes('22800')) ?? w.find('[data-testid="paper-order"]')
  await row.find('[data-testid="paper-lots"]').setValue(String(lots))
  for (const box of w.findAll('[data-testid="paper-price"]')) await box.setValue('41.00')
  const ack = q(w, 'paper-not-live-ack')
  if (ack.exists()) await ack.setValue(true)
}
async function press(w) {
  await q(w, 'paper-confirm-button').trigger('click')
  await flushPromises()
}
async function wait(ms) {
  await vi.advanceTimersByTimeAsync(ms)
  await flushPromises()
}

describe.each([
  ['Positions', {}],
  ['Alerts door', { exitOnlyFor: '1' }],
])('%s: a held exit with a lost reply is locked until the legs are read again', (_door, props) => {
  const URL = '/paper/strategies/1/orders'
  const posts = () => calls.filter((c) => c.method === 'POST' && c.url === URL)
  const data = (units, after = false) => { // `after`: the book once the exit is stored (the Alerts door exits the other open legs in full)
    const d = JSON.parse(JSON.stringify(LIST))
    const g = d.strategies.find((x) => x.strategy_id === 1)
    Object.assign(g, { held: HELD, position_kind: 'real', stored_not_sent: true })
    g.positions.find((p) => p.contract_id === 776).net_quantity = units
    if (after && props.exitOnlyFor) for (const p of g.positions) if (p.contract_id !== 776) p.net_quantity = 0
    return d
  }
  async function ask(w) { // the Alerts door has no list: it opens its one dialog on mount
    if (!props.exitOnlyFor) {
      const box = q(w, 'select-leg-1-776')
      if (!box.element.checked) await box.setValue(true)
      await q(w, 'exit-selected-1').trigger('click')
      await flushPromises()
    }
  }
  async function open() {
    answers = { 'GET /paper/strategies': data(260), [`POST ${URL}`]: lost }
    const router = createRouter({ history: createMemoryHistory(), routes: [{ path: '/', component: PaperStrategies }, { path: '/strategy/builder', component: { template: '<div/>' } }] })
    router.push('/')
    await router.isReady()
    const w = mount(PaperStrategies, { props, global: { plugins: [router] }, attachTo: document.body })
    mounted.push(w)
    await flushPromises()
    await ask(w)
    return w
  }
  const dialog = (w) => w.findComponent(PaperConfirmDialog)
  const oneLot = () => [{ contract_id: 776, side: 'SELL', quantity: 65, price: '41.00', kind: 'exit' }]

  it('2 of 4 lots, no answer: 1 lot is not posted; the re-read shows it stored and a later exit goes, under a new key', async () => {
    const w = await open()
    await fill(w, 2)
    await press(w)
    expect(posts()).toHaveLength(1)
    expect(dialog(w).props('locked')).toBe(true)
    await wait(6000) // past the dialog's own 5 s hold
    expect(q(w, 'paper-confirm-button').element.disabled).toBe(true)
    dialog(w).vm.$emit('confirm', oneLot(), null, false, 'retry-key')
    await flushPromises()
    expect(posts()).toHaveLength(1)
    answers['GET /paper/strategies'] = data(130, true) // the server's book: the 2 lots are booked
    await wait(30000)
    expect(exitLockFor(1)).toBeNull()
    expect(dialog(w).props('open')).toBe(false)
    if (props.exitOnlyFor) return expect([w.emitted('exit-read-stored')?.length, w.emitted('exit-placed')]).toEqual([1, undefined]) // the server answered that alert with the order
    answers[`POST ${URL}`] = stored
    await ask(w)
    await fill(w, 1)
    await press(w)
    expect(posts()).toHaveLength(2)
    expect(posts()[1].body.client_request_id).not.toBe(posts()[0].body.client_request_id)
  })
  it('not stored: legs unchanged past the commit window, Confirm is open again and the exit goes', async () => {
    const w = await open()
    await fill(w, 2)
    await press(w)
    await wait(200000)
    expect(exitLockFor(1)).toBeNull()
    expect(dialog(w).props('locked')).toBe(false)
    answers[`POST ${URL}`] = stored
    await fill(w, 1)
    await press(w)
    expect(posts()).toHaveLength(2)
  })
})

describe('Strategy Builder: a held exit or roll with a lost reply is locked until the book is read again', () => {
  const URL = '/paper/strategies/86/orders'
  const LEG = REAL.positions.find((p) => p.net_quantity !== 0)
  const book = (units) => ({ ...REAL, strategy_id: 86, name: '"IC"', position_kind: 'real', held: HELD,
    positions: REAL.positions.map((p) => (p.contract_id === LEG.contract_id ? { ...p, net_quantity: Math.sign(LEG.net_quantity) * units } : p)) })
  const CONTRACTS = REAL.positions.map((p) => ({ contract_id: p.contract_id, exchange_segment: 'NSE_FO', exchange_token: p.contract_id,
    instrument_type: p.instrument, expiry: p.expiry, strike: p.strike, lot_size: 65, symbol: `NIFTY${p.strike}${p.instrument}` }))
  const posts = () => calls.filter((c) => c.method === 'POST' && c.url === URL)
  const S = (w) => w.vm.$.setupState
  const side = LEG.net_quantity > 0 ? 'SELL' : 'BUY'
  const exitRow = (quantity) => ({ contract_id: LEG.contract_id, side, quantity, price: '41.00', kind: 'exit' })
  const addRow = { contract_id: 5576, side: 'BUY', quantity: 130, price: '41.00', kind: 'open' }
  async function open() {
    answers = {
      'GET /strategies': { strategies: [{ id: 86, position_kind: 'real' }] },
      [`POST ${URL}`]: lost,
      'GET /paper/strategies/86': book(260),
      'GET /catalogue/NIFTY/contracts?expiry=2026-11-03': { underlying: 'NIFTY', contracts: CONTRACTS },
      'POST /strategies/outcome': () => new Promise(() => {}),
      'POST /strategies/leg-edit': () => new Promise(() => {}),
    }
    const router = createRouter({ history: createMemoryHistory(), routes: [{ path: '/strategy/builder', component: StrategyBuilderPage }] })
    await router.push('/strategy/builder?strategy=86')
    await router.isReady()
    const w = mount(StrategyBuilderPage, { global: { plugins: [router], stubs: { PayoffChart: true } }, attachTo: document.body })
    mounted.push(w)
    await flushPromises()
    S(w).exitPaper(LEG.contract_id, 2)
    await flushPromises()
    return w
  }
  const send = async (w, rows, key) => {
    w.findComponent(PaperConfirmDialog).vm.$emit('confirm', rows, null, true, key)
    await flushPromises()
  }

  it.each([
    ['exit', [exitRow(130)], book(130)],
    ['roll', [exitRow(130), addRow], { ...book(130), positions: book(130).positions.map((p) => (p.contract_id === 5576 ? { ...p, net_quantity: 130, average: '41.00', average_text: '41.00' } : p)) }],
  ])('held %s of 2 of 4 lots, no answer: another lot count is not posted; the re-read frees the next exit', async (_what, rows, after) => {
    const w = await open()
    await send(w, rows, 'first-key')
    expect(posts()).toHaveLength(1)
    expect(S(w).exitBlocked).toBe(true)
    expect(w.findComponent(PaperConfirmDialog).props('locked')).toBe(true)
    await wait(6000)
    S(w).exitPaper(LEG.contract_id, 1)
    await flushPromises()
    await send(w, [exitRow(65)], 'retry-key')
    expect(posts()).toHaveLength(1)
    answers['GET /paper/strategies/86'] = after
    await wait(6000)
    expect(exitLockFor(86)).toBeNull()
    expect(S(w).exitBlocked).toBe(false)
    answers[`POST ${URL}`] = stored
    S(w).exitPaper(LEG.contract_id, 1)
    await flushPromises()
    await send(w, [exitRow(65)], 'later-key')
    expect(posts()).toHaveLength(2)
    expect(posts()[1].body.client_request_id).toBe('later-key')
  })
})
