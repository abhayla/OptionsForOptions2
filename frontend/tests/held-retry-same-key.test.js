// A held exit whose reply was lost is re-sent under the SAME request key, whatever the price text then says (ADR-016..019, ADR-330 (79)):
// the typed price is not part of the key's identity, so the server answers 581 (same key, other body: unknown to the page) and never books twice.
// Both doors: the Positions list (the Alerts door mounts it too) and the Strategy Builder.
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
import StrategyBuilderPage from '@/pages/StrategyBuilderPage.vue'
import { resetActiveAlerts } from '@/lib/paperAlerts'
import { keySigOf, orderKeyFor, resetExitLocks } from '@/lib/unknownLocks'

const HELD = { source: 'held_elsewhere', entry_at: '2026-11-20T04:00:00Z', broker: null, rules_start_at: null }
const lost = () => Promise.reject({ message: 'x', status: 503, parts: null })
const mounted = []
const t = (id) => document.querySelector(`[data-testid="${id}"]`)
const q = (w, id) => w.find(`[data-testid="${id}"]`)

beforeEach(() => { vi.useFakeTimers(); calls.length = 0; resetActiveAlerts(); resetExitLocks(); globalThis.localStorage?.clear(); globalThis.sessionStorage?.clear() })
afterEach(() => { mounted.splice(0).forEach((w) => w.unmount()); vi.useRealTimers(); document.body.innerHTML = '' })

async function confirmWithPrice(w, price) {
  await q(w, 'paper-price').setValue(price)
  const ack = q(w, 'paper-not-live-ack') // prices not live: the line is ticked first (ADR-330 (28), (79))
  if (ack.exists()) await ack.setValue(true)
  await q(w, 'paper-confirm-button').trigger('click')
  await flushPromises()
}

// A lost reply locks a held exit until a read of the legs sent past the commit window says "not stored"; that keeps the key for the resend.
async function untilDecided() {
  await vi.advanceTimersByTimeAsync(200000)
  await flushPromises()
}

describe('Positions: the key of a held exit does not depend on the typed price', () => {
  const URL = '/paper/strategies/1/orders'
  const posts = () => calls.filter((c) => c.method === 'POST' && c.url === URL)
  const keys = () => posts().map((c) => c.body.client_request_id)
  const data = () => {
    const d = JSON.parse(JSON.stringify(LIST))
    Object.assign(d.strategies.find((x) => x.strategy_id === 1), { held: HELD, position_kind: 'real', stored_not_sent: true })
    return d
  }
  async function open() {
    answers = { 'GET /paper/strategies': data(), [`POST ${URL}`]: lost }
    const router = createRouter({ history: createMemoryHistory(), routes: [{ path: '/', component: PaperStrategies }, { path: '/strategy/builder', component: { template: '<div/>' } }] })
    router.push('/')
    await router.isReady()
    const w = mount(PaperStrategies, { global: { plugins: [router] }, attachTo: document.body })
    mounted.push(w)
    await flushPromises()
    await ask(w)
    return w
  }
  async function ask(w) {
    const box = q(w, 'select-leg-1-776')
    if (!box.element.checked) await box.setValue(true)
    await q(w, 'exit-selected-1').trigger('click')
    await flushPromises()
  }
  for (const [first, second] of [['41.00', '41.05'], ['41.00', '41']]) {
    it(`retyped "${second}" after "${first}", same dialog: the key held is the only one that can go`, async () => {
      const w = await open()
      await confirmWithPrice(w, first)
      await confirmWithPrice(w, second)
      expect(keys()[0]).toMatch(/\S{8,}/)
      expect(new Set(keys()).size).toBe(1)
    })
    it(`retyped "${second}" after "${first}", dialog closed and opened again`, async () => {
      const w = await open()
      await confirmWithPrice(w, first)
      await q(w, 'paper-cancel').trigger('click')
      await flushPromises()
      await untilDecided()
      await ask(w)
      await confirmWithPrice(w, second)
      expect(posts()).toHaveLength(2)
      expect(keys()[1]).toBe(keys()[0])
    })
  }
})

describe('Strategy Builder: the key of a held exit does not depend on the typed price', () => {
  const URL = '/paper/strategies/86/orders'
  const BOOK = { ...REAL, strategy_id: 86, name: '"IC"', position_kind: 'real', held: HELD }
  const OPEN_IDS = BOOK.positions.filter((p) => p.net_quantity !== 0).map((p) => p.contract_id)
  const CONTRACTS = REAL.positions.map((p) => ({ contract_id: p.contract_id, exchange_segment: 'NSE_FO', exchange_token: p.contract_id,
    instrument_type: p.instrument, expiry: p.expiry, strike: p.strike, lot_size: 65, symbol: `NIFTY${p.strike}${p.instrument}` }))
  const posts = () => calls.filter((c) => c.method === 'POST' && c.url === URL)
  const keys = () => posts().map((c) => c.body.client_request_id)
  async function open() {
    answers = {
      'GET /strategies': { strategies: [{ id: 86, position_kind: 'real' }] },
      [`POST ${URL}`]: lost,
      'GET /paper/strategies/86': BOOK,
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
    await ask(w)
    return w
  }
  async function ask(w) {
    w.vm.$.setupState.exitPaper(OPEN_IDS[0], 1)
    await flushPromises()
  }
  for (const [first, second] of [['41.00', '41.05'], ['41.00', '41']]) {
    it(`retyped "${second}" after "${first}", dialog closed and opened again`, async () => {
      const w = await open()
      await confirmWithPrice(w, first)
      expect(t('paper-cancel')).not.toBeNull()
      await q(w, 'paper-cancel').trigger('click')
      await flushPromises()
      await untilDecided()
      await ask(w)
      await confirmWithPrice(w, second)
      expect(posts()).toHaveLength(2)
      expect(keys()[1]).toBe(keys()[0])
    })
  }
  it('prices not live: a per-leg held exit carries the tick the user made', async () => {
    const w = await open()
    expect(q(w, 'paper-not-live-ack').exists()).toBe(true)
    expect(q(w, 'paper-confirm-button').element.disabled).toBe(true)
    await confirmWithPrice(w, '41.00')
    expect(posts()).toHaveLength(1)
    expect(posts()[0].body.prices_not_live_confirmed).toBe(true)
    expect(posts()[0].body.orders.map((o) => [o.kind, o.price])).toEqual([['exit', '41.00']])
  })
})

describe('orderKeyFor: the price is no part of an exit\'s identity', () => {
  const rows = (price, quantity = 65) => [{ contract_id: 7, side: 'SELL', quantity, price, kind: 'exit' }]
  it('a key held for the full text answers another price text', () => {
    expect(orderKeyFor(5, JSON.stringify(rows('41.00')), 'k1')).toBe('k1')
    expect(orderKeyFor(5, JSON.stringify(rows('41')), 'k2')).toBe('k1')
    expect(orderKeyFor(5, keySigOf(rows('41.05')), 'k3')).toBe('k1')
  })
  it('a text that is not an order list is compared as it is (the Execute page)', () => {
    expect(orderKeyFor(6, '{"action":"exit","revision":1}', 'k1')).toBe('k1')
    expect(orderKeyFor(6, '{"action":"entry","revision":1}', 'k2')).toBe('k2')
  })
  it('another quantity is another action', () => {
    expect(orderKeyFor(5, keySigOf(rows('41.00')), 'k1')).toBe('k1')
    expect(orderKeyFor(5, keySigOf(rows('41.00', 130)), 'k2')).toBe('k2')
  })
})
