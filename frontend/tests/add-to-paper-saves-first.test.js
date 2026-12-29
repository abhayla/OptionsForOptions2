// ADR-332 (owner 23 Dec 2026): Add to Paper on a saved strategy with unsaved changes saves them first, so the opening plan
// is what the user saw. A save that is refused sends no order; nothing changed means no save.
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import { createMemoryHistory, createRouter } from 'vue-router'
import StrategyBuilderPage from '@/pages/StrategyBuilderPage.vue'
import { netLegsFromBook } from '@/lib/paperDrafts'
import REAL from './fixtures/paper-book-63.json'
import { confirmPaperName, tickNotLive } from './helpers/paperName'

const calls = []
let answers = {}
vi.mock('@/services/api', async (importActual) => {
  const actual = await importActual()
  const respond = (method, url, body) => {
    calls.push({ method, url, body })
    const a = answers[`${method} ${url}`]
    if (a === undefined) return Promise.reject(new Error(`unmocked ${method} ${url}`))
    return typeof a === 'function' ? a(body) : Promise.resolve({ data: a })
  }
  return { ...actual, default: { get: (u) => respond('GET', u), post: (u, b) => respond('POST', u, b), put: (u, b) => respond('PUT', u, b) } }
})

const t = (w, id) => w.find(`[data-testid="${id}"]`)
const CONTRACTS = REAL.positions.map((p) => ({ contract_id: p.contract_id, exchange_segment: 'NSE_FO', exchange_token: p.contract_id,
  instrument_type: p.instrument, expiry: p.expiry, strike: p.strike, lot_size: 65, symbol: `NIFTY${p.strike}${p.instrument}` }))
const PLAN = () => netLegsFromBook(REAL, CONTRACTS).map((l, i) => ({ ...l, id: `leg-${i}`, typed: false, captured_at: REAL.answered_at }))
const BOOK_70 = { ...REAL, strategy_id: 70, name: '"Iron"' }
const writes = () => calls.filter((c) => (c.method === 'PUT' && c.url === '/strategies/70') || c.url === '/paper/strategies/70/orders')

beforeEach(() => {
  calls.length = 0
  let posts = 0
  answers = {
    'GET /strategies': { strategies: [] },
    'GET /market/exit-state': { closed: false, sentence: null, next_open_at: null },
    'POST /strategies': { id: 70, revision: 1, name: '"Iron"' },
    'GET /strategies/70': { id: 70, position_kind: 'none' },
    'PUT /strategies/70': { id: 70, revision: 2, name: '"Iron"' },
    // the first add is refused: the strategy stays saved, with no paper order
    'POST /paper/strategies/70/orders': () => (++posts === 1 ? Promise.reject({ status: 422, parts: { what_happened: 'Refused for a test reason.' } }) : Promise.resolve({ data: BOOK_70 })),
    'GET /paper/strategies/70': BOOK_70,
    'GET /catalogue/NIFTY/contracts?expiry=2026-11-03': { underlying: 'NIFTY', contracts: CONTRACTS },
    'POST /strategies/outcome': () => new Promise(() => {}),
    'POST /strategies/leg-edit': () => new Promise(() => {}),
  }
})

async function savedStrategy() {
  const router = createRouter({ history: createMemoryHistory(), routes: [{ path: '/strategy/builder', component: StrategyBuilderPage }, { path: '/positions/current-positions', component: { template: '<p />' } }] })
  await router.push('/strategy/builder')
  await router.isReady()
  const w = mount(StrategyBuilderPage, { global: { plugins: [router], stubs: { PayoffChart: true } } })
  await flushPromises()
  w.vm.$.setupState.setLegs(PLAN())
  await flushPromises()
  await t(w, 'add-to-paper').trigger('click')
  await flushPromises()
  await confirmPaperName(w)
  await confirm(w)
  await t(w, 'paper-cancel').trigger('click')
  await flushPromises()
  calls.length = 0
  return w
}
async function confirm(w) {
  await tickNotLive(w)
  await t(w, 'paper-confirm-button').trigger('click')
  await flushPromises()
}
async function reprice(w, price) {
  w.vm.$.setupState.setLegs(PLAN().map((l, i) => (i === 0 ? { ...l, planned_entry: price } : l)))
  await flushPromises()
}
async function addAgain(w) {
  await t(w, 'add-to-paper').trigger('click')
  await flushPromises()
  await confirm(w)
}

describe('Add to Paper saves an edited saved strategy before it adds', () => {
  it('sends the on-screen planned price first, then the order', async () => {
    const w = await savedStrategy()
    await reprice(w, '70.00')
    await addAgain(w)
    expect(writes().map((c) => c.method)).toEqual(['PUT', 'POST'])
    expect(writes()[0].body.legs[0].planned_entry).toBe('70.00')
    expect(writes()[0].body.expected_revision).toBe(1)
    w.unmount()
  })
  it('a refused save sends no order and says why', async () => {
    const w = await savedStrategy()
    answers['PUT /strategies/70'] = () => Promise.reject({ status: 409, parts: { what_happened: 'Changed in another tab.' } })
    await reprice(w, '70.00')
    await addAgain(w)
    expect(writes().map((c) => c.method)).toEqual(['PUT'])
    expect(w.text()).toContain('Changed in another tab.')
    w.unmount()
  })
  it('nothing changed: no save, only the order', async () => {
    const w = await savedStrategy()
    await addAgain(w)
    expect(writes().map((c) => c.method)).toEqual(['POST'])
    w.unmount()
  })
  it('a real position is not saved: only the order goes, and the server answers it', async () => {
    const w = await savedStrategy()
    answers['GET /strategies/70'] = { id: 70, position_kind: 'real' }
    await reprice(w, '70.00')
    await addAgain(w)
    expect(writes().map((c) => c.method)).toEqual(['POST'])
    w.unmount()
  })
  it('a position kind that cannot be read: nothing is saved and nothing is sent', async () => {
    const w = await savedStrategy()
    answers['GET /strategies/70'] = { id: 70, position_kind: 'unknown' }
    await reprice(w, '70.00')
    await addAgain(w)
    expect(writes()).toEqual([])
    w.unmount()
  })
  it('legs the page cannot compare (after delete and Undo) are saved first', async () => {
    const w = await savedStrategy()
    w.vm.$.setupState.onSaved(70, 1, '"Iron"')
    await reprice(w, '70.00')
    await addAgain(w)
    expect(writes().map((c) => c.method)).toEqual(['PUT', 'POST'])
    w.unmount()
  })
})

// ADR-330 (67): the server's line when the margin was not checked is printed after the orders are placed
describe('the margin line of the order reply', () => {
  const LINE = 'Margin not checked: Zerodha is not connected.'
  const CIRCUIT = 'Circuit limit not checked: Zerodha is not connected.'
  it('is shown as sent after Add to Paper, with the circuit line', async () => {
    const w = await savedStrategy()
    answers['POST /paper/strategies/70/orders'] = { ...BOOK_70, margin_note: LINE, circuit_note: CIRCUIT }
    await addAgain(w)
    expect(t(w, 'paper-margin-note').text()).toBe(LINE)
    expect(t(w, 'paper-circuit-note').text()).toBe(CIRCUIT)
    w.unmount()
  })
  it('a checked margin says whose holdings Zerodha counted (ADR-372)', async () => {
    const w = await savedStrategy()
    const checked = 'Margin worked out by Zerodha with your real holdings, not your paper ones.'
    answers['POST /paper/strategies/70/orders'] = { ...BOOK_70, margin_note: checked, circuit_note: null }
    await addAgain(w)
    expect(t(w, 'paper-margin-note').text()).toBe(checked)
    w.unmount()
  })
  it('is not shown when the reply carries none', async () => {
    const w = await savedStrategy()
    await addAgain(w)
    expect(t(w, 'paper-margin-note').exists()).toBe(false)
    expect(t(w, 'paper-circuit-note').exists()).toBe(false)
    w.unmount()
  })
})
