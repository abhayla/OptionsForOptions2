// Issue 960: what was left after the leg-edit fix (953). A change the user made while a leg edit was still waiting is kept, or
// the screen says why it was not. Every POST /strategies/leg-edit reply here is held back and released by the test.
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import { h } from 'vue'
import { createMemoryHistory, createRouter, RouterView } from 'vue-router'
import StrategyBuilderPage from '@/pages/StrategyBuilderPage.vue'
import { useBuilderHold } from '@/stores/builderHold'
import REAL0 from './fixtures/paper-book-63.json'
import OUTCOME from './fixtures/outcome-condor.json'
import { withClosed } from './_closedRows'

const BOOK = withClosed(REAL0)
const calls = []
const edits = []
let answers = {}
vi.mock('@/services/api', async (importActual) => {
  const actual = await importActual()
  const respond = (method, url, body) => {
    calls.push({ method, url, body })
    if (url === '/strategies/leg-edit') {
      if (body.edit.control === 'read') return new Promise(() => {})
      return new Promise((resolve, reject) => edits.push({ body, resolve, reject }))
    }
    const a = answers[`${method} ${url}`]
    if (a === undefined) return Promise.reject(new Error(`unmocked ${method} ${url}`))
    return typeof a === 'function' ? a(body) : Promise.resolve({ data: a })
  }
  return { ...actual, default: { get: (u) => respond('GET', u), post: (u, b) => respond('POST', u, b), put: (u, b) => respond('PUT', u, b) } }
})

const t = (w, id) => w.find(`[data-testid="${id}"]`)
const all = (w, id) => w.findAll(`[data-testid="${id}"]`)
const leg = (n, extra = {}) => ({ id: `l${n}`, underlying: 'NIFTY', instrument_id: `NSE_FO:${n}`, contract_id: n, lot_size: 65,
  action: 'SELL', lots: 1, planned_entry: '48.00', captured_at: '2026-11-23T05:00:00Z', expiry: '2026-11-25', instrument_type: 'PE', strike: `23${n}00.00`, ...extra })

/** The server's answer to a held request: its own legs with the edit applied; `change` alters one leg (a moved contract). */
function reply(held, change = {}) {
  const { legs, edit, seq } = held.body
  const out = legs.map((l, i) => {
    const n = Number(l.instrument_id.split(':')[1])
    const lots = edit.control === 'multiplier' ? l.base_lots * edit.multiplier : l.lots
    return { instrument_id: l.instrument_id, contract_id: n, lot_size: 65, action: l.action, lots, base_lots: l.base_lots, quantity: lots * 65,
      planned_entry: l.planned_entry, captured_at: l.captured_at, included: edit.control === 'include' && (edit.index ?? i) === i ? edit.included : l.included,
      price_source: l.typed ? 'typed' : 'captured', hedge: false, instrument: 'PE', strike: `23${n}00.00`, expiry: '2026-11-25', ...change[i] }
  })
  return { data: { seq, legs: out, outcome: null, shape_name: null } }
}
async function release(change) {
  const [held] = edits.splice(0, 1)
  held.resolve(reply(held, change))
  await flushPromises()
}
const REFUSED = 'That move is refused for a test reason.'
async function refuse() {
  const [held] = edits.splice(0, 1)
  held.reject({ status: 422, parts: { what_happened: REFUSED } })
  await flushPromises()
}
const MOVED = { instrument_id: 'NSE_FO:9', contract_id: 9, strike: '23900.00', planned_entry: '30.00' }

beforeEach(() => {
  calls.length = 0
  edits.length = 0
  useBuilderHold().clear()
  answers = {
    'GET /strategies': { strategies: [] },
    'GET /market/exit-state': { closed: false, sentence: null, next_open_at: null },
    'POST /strategies': { id: 70, revision: 1, name: 'Iron' },
    'POST /strategies/outcome': () => new Promise(() => {}),
  }
})

const state = (w) => w.findComponent(StrategyBuilderPage).vm.$.setupState
async function app(query = {}, legs = [leg(1), leg(2)], from = null) {
  const Blank = { render: () => h('div') }
  const router = createRouter({ history: createMemoryHistory(), routes: [
    { path: '/strategy/builder', name: 'strategies-strategy-builder', component: StrategyBuilderPage },
    { path: '/market/option-chain', name: 'market-option-chain', component: Blank },
    { path: '/home', name: 'home', component: Blank },
  ] })
  if (from) await router.push(from)
  await router.push({ path: '/strategy/builder', query })
  await router.isReady()
  const w = mount({ render: () => h(RouterView) }, { global: { plugins: [router], stubs: { PayoffChart: true } }, attachTo: document.body })
  await flushPromises()
  if (legs) state(w).setLegs(legs)
  await flushPromises()
  return { w, router }
}
const plus = async (w, i = 0) => { await all(w, 'strike-plus')[i].trigger('click'); await flushPromises() }

describe('issue 960 item 4: leaving for the Option Chain while a leg edit is waiting', () => {
  it('waits for the edit and holds the legs it landed', async () => {
    const { w, router } = await app()
    await plus(w)
    void router.push('/market/option-chain')
    await flushPromises()
    expect(router.currentRoute.value.name).toBe('strategies-strategy-builder')
    await release({ 0: MOVED })
    expect(router.currentRoute.value.name).toBe('market-option-chain')
    expect(useBuilderHold().held.legs.map((l) => l.instrument_id)).toEqual(['NSE_FO:9', 'NSE_FO:2'])
    w.unmount()
  })
  it('a refused edit keeps the builder open with the refusal on it; the next click leaves', async () => {
    const { w, router } = await app()
    await plus(w)
    void router.push('/market/option-chain')
    await flushPromises()
    await refuse()
    expect(router.currentRoute.value.name).toBe('strategies-strategy-builder')
    expect(t(w, 'edit-error').text()).toContain(REFUSED)
    await router.push('/market/option-chain')
    await flushPromises()
    expect(router.currentRoute.value.name).toBe('market-option-chain')
    w.unmount()
  })
  it('a second navigation while waiting wins: the late reply does not take the user to the chain', async () => {
    const { w, router } = await app()
    await plus(w)
    void router.push('/market/option-chain')
    await flushPromises()
    void router.push('/home')
    await flushPromises()
    await release({ 0: MOVED })
    expect(router.currentRoute.value.name).toBe('strategies-strategy-builder')
    expect(document.body.textContent).toContain('Leave the builder?')
    w.unmount()
  })
})

describe('issue 960: every leave waits for a waiting leg edit, then asks as if it had already landed', () => {
  const question = (w) => (t(w, 'leave-question').exists() ? t(w, 'leave-question').text() : null)
  async function savedApp(from = null) {
    const made = await app({}, [leg(1), leg(2)], from)
    await t(made.w, 'save-draft').trigger('click')
    await t(made.w, 'name-form').trigger('submit')
    await flushPromises()
    expect(state(made.w).savedId).toBe(70)
    return made
  }
  const go = async (to) => { void to(); await flushPromises() }

  it('a saved strategy with a strike step waiting: Home asks once the step has landed; Stay keeps it', async () => {
    const { w, router } = await savedApp()
    await plus(w)
    await go(() => router.push('/home'))
    expect([router.currentRoute.value.name, question(w)]).toEqual(['strategies-strategy-builder', null])
    await release({ 0: MOVED })
    expect(question(w)).toBe('Leave the builder? The 2 unsaved legs will be lost.')
    await t(w, 'leave-stay').trigger('click')
    await flushPromises()
    expect(router.currentRoute.value.name).toBe('strategies-strategy-builder')
    expect(state(w).legs[0].instrument_id).toBe('NSE_FO:9')
    w.unmount()
  })
  it('an include tick waiting: the strategy stays saved, so Home is reached with no question', async () => {
    const { w, router } = await savedApp()
    await t(w, 'tick-all').setValue(false)
    await flushPromises()
    await go(() => router.push('/home'))
    expect(router.currentRoute.value.name).toBe('strategies-strategy-builder')
    await release()
    expect(router.currentRoute.value.name).toBe('home')
    w.unmount()
  })
  it('browser Back waits and asks too; Leave goes back', async () => {
    const { w, router } = await savedApp('/home')
    await plus(w)
    await go(() => router.back())
    expect(router.currentRoute.value.name).toBe('strategies-strategy-builder')
    await release({ 0: MOVED })
    expect(question(w)).toBe('Leave the builder? The 2 unsaved legs will be lost.')
    await t(w, 'leave-leave').trigger('click')
    await flushPromises()
    expect(router.currentRoute.value.name).toBe('home')
    w.unmount()
  })
  it('a running trade: the question counts the change that was waiting', async () => {
    const catalogue = { underlying: 'NIFTY', contracts: BOOK.positions.map((p) => ({ contract_id: p.contract_id, exchange_segment: 'NSE_FO', exchange_token: p.contract_id,
      instrument_type: p.instrument, expiry: p.expiry, strike: p.strike, lot_size: 65, symbol: `NIFTY${p.strike}${p.instrument}` })) }
    answers = { ...answers, 'GET /paper/strategies/63': BOOK, 'GET /catalogue/NIFTY/contracts?expiry=2026-11-03': catalogue, 'POST /strategies/outcome': OUTCOME }
    const { w, router } = await app({ strategy: '63' }, null)
    state(w).editLeg({ control: 'multiplier', multiplier: 2 })
    await flushPromises()
    await go(() => router.push('/home'))
    expect([router.currentRoute.value.name, question(w)]).toEqual(['strategies-strategy-builder', null])
    await release()
    const n = state(w).pendingOrders.length
    expect(n).toBeGreaterThan(0)
    expect(question(w)).toBe(`Leave the builder? The ${n} pending change${n === 1 ? '' : 's'} will be lost.`)
    w.unmount()
  })
  it('an edit that gets no answer does not trap: when the request times out the message shows and the next click leaves', async () => {
    const { w, router } = await savedApp()
    await plus(w)
    await go(() => router.push('/home'))
    edits.splice(0, 1)[0].reject({ status: null, code: 'ECONNABORTED' }) // services/api.js: every request ends after 10 s
    await flushPromises()
    expect(router.currentRoute.value.name).toBe('strategies-strategy-builder')
    expect(t(w, 'edit-error').text()).toContain('could not get an answer')
    await router.push('/home')
    await flushPromises()
    expect(router.currentRoute.value.name).toBe('home')
    w.unmount()
  })
})

describe('issue 960 item 5: a price typed, not yet sent, while a strike step is waiting', () => {
  it('says the typed price was not applied, and does not bring the old text back', async () => {
    const { w } = await app()
    await plus(w)
    await all(w, 'price-input')[0].setValue('52.00')
    await release({ 0: MOVED })
    expect(all(w, 'price-input')[0].element.value).toBe('30.00')
    expect(t(w, 'edit-error').text()).toContain('This leg moved to another contract, so the price you typed was not applied. Type it again.')
    expect(edits).toHaveLength(0)
    await plus(w)
    await release({ 0: { instrument_id: 'NSE_FO:1', contract_id: 1, planned_entry: '48.00' } })
    expect(all(w, 'price-input')[0].element.value).toBe('48.00')
    w.unmount()
  })
  it('a dropped text is never sent as a price, even when a later queued edit brings the leg back to its contract', async () => {
    const { w } = await app()
    await all(w, 'strike-minus')[0].trigger('click')
    state(w).editLeg({ control: 'multiplier', multiplier: 2 })
    await plus(w)
    await all(w, 'price-input')[0].setValue('3')
    await release({ 0: MOVED })
    await release()
    await release({ 0: { instrument_id: 'NSE_FO:1', contract_id: 1, strike: '23100.00', planned_entry: '48.00' } })
    await all(w, 'price-input')[0].trigger('blur')
    await flushPromises()
    expect(edits.map((e) => e.body.edit.control)).toEqual([])
    expect(all(w, 'price-input')[0].element.value).toBe('48.00')
    expect(t(w, 'edit-error').text()).toContain('the price you typed was not applied')
    w.unmount()
  })
  it('says nothing when the step is refused: the typed text stays', async () => {
    const { w } = await app()
    await plus(w)
    await all(w, 'price-input')[0].setValue('52.00')
    await refuse()
    expect(all(w, 'price-input')[0].element.value).toBe('52.00')
    expect(t(w, 'edit-error').text()).not.toContain('price you typed')
    w.unmount()
  })
})

describe('issue 960: a control the user picked in shows what the legs hold once a refused edit settles', () => {
  it('tick-all', async () => {
    const { w } = await app()
    await t(w, 'tick-all').setValue(false)
    await flushPromises()
    await refuse()
    expect(t(w, 'tick-all').element.checked).toBe(true)
    w.unmount()
  })
  it('tick-all showing "some" keeps its dash', async () => {
    const { w } = await app({}, [leg(1), leg(2, { included: false })])
    await t(w, 'tick-all').setValue(true)
    await flushPromises()
    await refuse()
    expect([t(w, 'tick-all').element.checked, t(w, 'tick-all').element.indeterminate]).toEqual([false, true])
    w.unmount()
  })
  it('the expiry list of one leg', async () => {
    answers['GET /catalogue/NIFTY/expiries'] = { expiries: ['2026-11-25', '2026-12-02'], expiry_days: [] }
    const { w } = await app()
    const select = all(w, 'leg-expiry-select')[0]
    await select.setValue('2026-12-02')
    await flushPromises()
    await refuse()
    expect(select.element.value).toBe('2026-11-25')
    w.unmount()
  })
})

describe('issue 960: a per-leg Exit clicked while a multiplier edit is waiting', () => {
  it('opens no dialog, stores nothing, and the row says why', async () => {
    const catalogue = { underlying: 'NIFTY', contracts: BOOK.positions.map((p) => ({ contract_id: p.contract_id, exchange_segment: 'NSE_FO', exchange_token: p.contract_id,
      instrument_type: p.instrument, expiry: p.expiry, strike: p.strike, lot_size: 65, symbol: `NIFTY${p.strike}${p.instrument}` })) }
    answers = { ...answers, 'GET /paper/strategies/63': BOOK, 'GET /catalogue/NIFTY/contracts?expiry=2026-11-03': catalogue, 'POST /strategies/outcome': OUTCOME }
    const { w } = await app({ strategy: '63' }, null)
    state(w).editLeg({ control: 'multiplier', multiplier: 2 })
    await flushPromises()
    await all(w, 'net-exit')[0].trigger('click')
    await flushPromises()
    await release()
    expect(state(w).paperDialog).toBe(false)
    expect(calls.filter((c) => c.method === 'POST' && c.url.startsWith('/paper/'))).toEqual([])
    expect(all(w, 'net-exit-reason')[0].text()).not.toBe('')
    w.unmount()
  })
})

describe('issue 960: the address is rewritten while the trip to the Option Chain is waiting', () => {
  async function savingAndLeaving() {
    let saved
    answers['POST /strategies'] = () => new Promise((resolve) => (saved = () => resolve({ data: { id: 70, revision: 1, name: 'Iron' } })))
    const { w, router } = await app()
    await t(w, 'save-draft').trigger('click')
    await t(w, 'name-form').trigger('submit')
    await flushPromises()
    await plus(w)
    void router.push('/market/option-chain')
    await flushPromises()
    return { w, router, land: async () => { saved(); await flushPromises() } }
  }
  it('a Save reply landing then does not lose the click, and the builder address names the strategy on return', async () => {
    const { w, router, land } = await savingAndLeaving()
    await land()
    expect(router.currentRoute.value.fullPath).toBe('/strategy/builder?strategy=70')
    await release({ 0: MOVED })
    expect(router.currentRoute.value.name).toBe('market-option-chain')
    router.back()
    await flushPromises()
    expect(router.currentRoute.value.fullPath).toBe('/strategy/builder?strategy=70')
    w.unmount()
  })
  it('a refusal after that Save still keeps the builder open', async () => {
    const { w, router, land } = await savingAndLeaving()
    await land()
    await refuse()
    expect(router.currentRoute.value.name).toBe('strategies-strategy-builder')
    expect(t(w, 'edit-error').text()).toContain(REFUSED)
    w.unmount()
  })
  it('a newer navigation inside the builder still wins over the waiting click', async () => {
    const { w, router, land } = await savingAndLeaving()
    await router.push('/strategy/builder?view=other')
    await land()
    await release({ 0: MOVED })
    expect(router.currentRoute.value.name).toBe('strategies-strategy-builder')
    w.unmount()
  })
})

describe('issue 960 item 6: a stepped contract with no price', () => {
  it('Save stores the leg without a planned entry (ADR-085 reprice on reopening), never a made-up or old price', async () => {
    const { w } = await app()
    await plus(w)
    await release({ 0: { ...MOVED, planned_entry: null, captured_at: null, price_reason: 'no_live_price' } })
    expect(all(w, 'price-input')[0].element.value).toBe('')
    await t(w, 'save-draft').trigger('click')
    await t(w, 'name-form').trigger('submit')
    await flushPromises()
    const [first] = calls.find((c) => c.method === 'POST' && c.url === '/strategies').body.legs
    expect(first.contract_id).toBe(9)
    expect(first).not.toHaveProperty('planned_entry')
    w.unmount()
  })
  it('Add to Paper offers no price for that leg, and Confirm stays off until one is typed', async () => {
    const { w } = await app()
    await plus(w)
    await release({ 0: { ...MOVED, planned_entry: null, captured_at: null, price_reason: 'no_live_price' } })
    await t(w, 'add-to-paper').trigger('click')
    await t(w, 'name-form').trigger('submit')
    await flushPromises()
    expect(all(w, 'paper-price')[0].element.value).toBe('')
    expect(t(w, 'paper-confirm-button').element.disabled).toBe(true)
    expect(calls.filter((c) => c.method === 'POST' && c.url.startsWith('/paper/'))).toEqual([])
    w.unmount()
  })
})
