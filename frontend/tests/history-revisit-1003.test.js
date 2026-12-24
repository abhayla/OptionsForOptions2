// Issue 1003: browser Back then Forward re-applied the chain's added picks (one short became two). Real pages on a real
// web-history router (memory history carries no history state), harness as tests/chain-trip-adr329.test.js.
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import { h } from 'vue'
import { createRouter, createWebHistory, RouterView } from 'vue-router'
import { createPinia, setActivePinia } from 'pinia'
import { echoSeq } from './helpers/echoSeq'

const calls = []
let answers = {}
vi.mock('@/services/api', async (importActual) => {
  const actual = await importActual()
  const respond = (method, url, body) => {
    calls.push({ method, url, body })
    const a = answers[`${method} ${url}`]
    if (a === undefined && url.startsWith('/paper/strategies/')) return Promise.reject({ status: 404 })
    if (a === undefined && url === '/settings') return Promise.resolve({ data: settingsData() })
    if (a === undefined && url.startsWith('/catalogue/') && url.endsWith('/expiries')) return Promise.resolve({ data: { expiries: ['2026-10-13'] } })
    if (a === undefined) return Promise.reject(new Error(`unmocked ${method} ${url}`))
    return typeof a === 'function' ? a(body) : Promise.resolve({ data: a })
  }
  return { ...actual, default: { get: (u) => respond('GET', u), post: (u, b) => respond('POST', u, b), put: (u, b) => respond('PUT', u, b) } }
})
import { settingsData } from './helpers/servedLots'
import StrategyBuilderPage from '@/pages/StrategyBuilderPage.vue'
import OptionChainPage from '@/pages/OptionChainPage.vue'
import { useBuilderHold } from '@/stores/builderHold'
import { useChainSelection } from '@/stores/chainSelection'
import { lotsRangeText } from '@/lib/legDoor'
import { paperOrdersFor } from '@/lib/paperDrafts'
import real from './fixtures/outcome-condor.json'
import { INVALID_LINK_PARTS } from '@/lib/draftLink'

class FakeSocket {
  static all = []
  constructor(url) { this.url = url; this.sent = []; this.readyState = 0; FakeSocket.all.push(this) }
  send(text) { this.sent.push(text) }
  close() { this.readyState = 3 }
  serverOpen() { this.readyState = 1; this.onopen?.() }
  serverPush(obj) { this.onmessage?.({ data: JSON.stringify(echoSeq(this, obj)) }) }
}
const t = (w, id) => w.find(`[data-testid="${id}"]`)
const BUILDER = 'strategies-strategy-builder'
const CHAIN = 'market-option-chain'
const AT = '2026-10-19T10:00:00+05:30'
const cell = (id) => ({ instrument_id: id, ltp: '100.00', bid: null, ask: null, change: null, oi: '1000', oi_change: null, volume: '5', health: 'available', at: AT, permitted: true, unavailable_reason: null })
// the chain rows: the four recorded condor contracts and two free ones (22900 CE, 22300 PE)
const ROWS = [['22200.00', null, 'NSE_FO:44595'], ['22300.00', null, 'NSE_FO:44701'], ['22400.00', null, 'NSE_FO:44604'],
  ['22800.00', 'NSE_FO:44624', null], ['22900.00', 'NSE_FO:44700', null], ['23000.00', 'NSE_FO:44632', null]]
const CHAIN_ANSWER = { state: 'LIVE', underlying: 'NIFTY', expiry: '2026-10-13', spot: '22700.00', spot_at: AT, spot_health: 'available', atm_strike: '22800.00',
  rows_missing: null, answered_at: AT, rows: ROWS.map(([strike, ce, pe]) => ({ strike, ce: ce ? cell(ce) : null, pe: pe ? cell(pe) : null })) }
const link = (legs) => JSON.stringify({ underlying: 'NIFTY', legs: legs.map((l) => ({ instrument_id: l.instrument_id, action: l.action, lots: l.lots, planned_entry: l.planned_entry, captured_at: l.captured_at })) })
const HELD = real.legs.slice(0, 3) // SELL 22800 CE, BUY 23000 CE, SELL 22400 PE
const HELD_LINK = link(HELD)
const token = (l) => Number(l.instrument_id.split(':')[1])
const savedLeg = (l) => ({ contract_id: token(l), contract_state: 'live', exchange_segment: 'NSE_FO', exchange_token: token(l), instrument: l.instrument, strike: l.strike,
  expiry: l.expiry, action: l.action, quantity: l.quantity, planned_entry: l.planned_entry, captured_at: l.captured_at, entry_source: 'captured' })
const SAVED = { id: 7, name: '"NIFTY Oct condor"', status: 'draft', revision: 3, created_at: '2026-10-13T04:00:00Z', updated_at: '2026-10-13T05:10:00Z',
  definition: { underlying: 'NIFTY', legs: real.legs.map(savedLeg) }, versions: [] }
const CATALOGUE = { underlying: 'NIFTY', contracts: real.legs.map((l) => ({ contract_id: token(l), exchange_segment: 'NSE_FO', exchange_token: token(l),
  instrument_type: l.instrument, expiry: l.expiry, strike: l.strike, lot_size: l.lot_size, symbol: l.symbol })) }

let router
let w
beforeEach(() => {
  setActivePinia(createPinia())
  FakeSocket.all = []
  vi.stubGlobal('WebSocket', FakeSocket)
  calls.length = 0
  answers = { 'GET /strategies': { strategies: [] }, 'GET /strategies/7': SAVED, 'GET /catalogue/NIFTY/contracts?expiry=2026-10-13': CATALOGUE,
    'POST /strategies/outcome': real, 'POST /strategies/leg-edit': () => new Promise(() => {}) }
})
afterEach(() => { w?.unmount(); vi.unstubAllGlobals() })

async function start(name, query = {}) {
  router = createRouter({ history: createWebHistory(), routes: [
    { path: '/strategies/strategy-builder', name: BUILDER, component: StrategyBuilderPage },
    { path: '/market/option-chain', name: CHAIN, component: OptionChainPage },
  ] })
  window.history.replaceState(null, '', '/')
  await router.push({ name, query })
  w = mount({ render: () => h(RouterView) }, { global: { plugins: [router], stubs: { PayoffChart: true } } })
  await flushPromises()
  if (name === CHAIN) await feed()
}
async function feed() {
  FakeSocket.all.at(-1).serverOpen()
  FakeSocket.all.at(-1).serverPush(CHAIN_ANSWER)
  await flushPromises()
}
const goChain = async () => { await router.push({ name: CHAIN }); await flushPromises(); await feed() }
const rowAt = (strike) => w.findAll('[data-testid="chain-row"]').find((r) => r.find('[data-testid="strike"]').text() === strike.replace(/\.00$/, ''))
const tick = async (strike, side, action) => {
  await rowAt(strike).get(`[data-testid="select-${side}"]`).setValue(true)
  await rowAt(strike).get(`[data-testid="${action}-${side}"]`).trigger('click')
}
const addSelected = async () => { await w.get('[data-testid="add-selected"]').trigger('click'); await flushPromises() }
const builder = () => w.findComponent(StrategyBuilderPage).vm.$.setupState
const rowCount = () => w.findAll('[data-testid="leg-row"]').length
const shown = () => builder().legs.map((l) => `${l.action} ${l.instrument_id} ${l.lots}`)
const noDialogs = () => ['dup-dialog', 'draft-replace-dialog', 'leave-dialog'].forEach((id) => expect(t(w, id).exists(), id).toBe(false))
const HELD_SHOWN = HELD.map((l) => `${l.action} ${l.instrument_id} 1`)
const closers = [(x) => t(x, 'dup-cancel').trigger('click'), (x) => t(x, 'modal-root').trigger('keydown', { key: 'Escape' }),
  (x) => t(x, 'modal-close').trigger('click'), (x) => t(x, 'modal-overlay').trigger('click')]

// jsdom moves through its history on a later task: wait for the router to finish the navigation
async function go(delta) {
  await new Promise((resolve) => {
    const off = router.afterEach(() => { off(); resolve() })
    router.go(delta)
  })
  await flushPromises()
  if (router.currentRoute.value.name === CHAIN) await feed()
}
const firstAdd = async (side = 'sell') => {
  await start(CHAIN)
  await tick('22800.00', 'ce', side)
  await addSelected()
}

describe('issue 1003: a history revisit of an Add Selected or draft-link entry never adds or changes legs', () => {
  it('Back then Forward after the first Add Selected keeps one short, however often', async () => {
    await firstAdd()
    expect(shown()).toEqual(['SELL NSE_FO:44624 1'])
    for (let i = 0; i < 2; i += 1) {
      await go(-1)
      await go(1)
      expect(router.currentRoute.value.name).toBe(BUILDER)
      expect(shown()).toEqual(['SELL NSE_FO:44624 1'])
      noDialogs()
    }
  })

  it('Back past a later Add Selected to the earlier entry asks nothing and adds nothing', async () => {
    await firstAdd()
    await goChain()
    useChainSelection().clear()
    await tick('22900.00', 'ce', 'buy')
    await addSelected()
    const two = ['SELL NSE_FO:44624 1', 'BUY NSE_FO:44700 1']
    expect(shown()).toEqual(two)
    for (const delta of [-1, -1, 1, 1]) await go(delta)
    await go(-2)
    expect(router.currentRoute.value.name).toBe(BUILDER)
    expect(shown()).toEqual(two)
    noDialogs()
  })

  it('a leg removed after the add does not come back with the revisit', async () => {
    await firstAdd()
    await goChain()
    useChainSelection().clear()
    await tick('22900.00', 'ce', 'buy')
    await addSelected()
    await builder().removeLeg(0)
    await flushPromises()
    await go(-1)
    await go(1)
    expect(shown()).toEqual(['BUY NSE_FO:44700 1'])
  })

  it('a draft link (no Add Selected) revisited after a chain trip is not added to the held legs', async () => {
    await start(BUILDER, { draft: HELD_LINK })
    await goChain()
    await go(-1)
    expect(router.currentRoute.value.name).toBe(BUILDER)
    expect(shown()).toEqual(HELD_SHOWN)
    noDialogs()
  })

  it('a NEW Add Selected of the same ticks still asks the usual question', async () => {
    await firstAdd()
    await goChain()
    await tick('22800.00', 'ce', 'sell')
    await addSelected()
    expect(t(w, 'dup-question').exists()).toBe(true)
  })
})

describe('issue 1003: a revisit of a draft entry whose legs are gone brings none back', () => {
  it('the only leg removed, then the chain and Back: still no leg', async () => {
    await firstAdd()
    await builder().removeLeg(0)
    await flushPromises()
    await goChain()
    await go(-1)
    expect(router.currentRoute.value.name).toBe(BUILDER)
    expect(shown()).toEqual([])
  })
})

describe('issue 1003 F2: a revisit adds nothing to an EMPTY builder; a first-time link still does', () => {
  it('Add Selected, the builder again with no link, the leg removed, then Back: no leg returns', async () => {
    await firstAdd()
    await router.push({ name: BUILDER })
    await flushPromises()
    await builder().removeLeg(0)
    await flushPromises()
    expect(shown()).toEqual([])
    await go(-1)
    expect(router.currentRoute.value.query.draft).toBeDefined()
    expect(shown()).toEqual([])
    noDialogs()
    await router.push({ name: BUILDER, query: { draft: HELD_LINK } })
    await flushPromises()
    expect(shown()).toEqual(HELD_SHOWN)
  })
})

describe('issue 960 F1: a page whose code fails to download does not take a later address write there', () => {
  const failing = () => Promise.reject(new Error('Failed to fetch dynamically imported module'))
  it.each([1, 2])('%i failed click(s), then Save: the builder stays', async (clicks) => {
    await start(BUILDER, { draft: HELD_LINK })
    router.addRoute({ path: '/elsewhere', name: 'elsewhere', component: failing })
    const off = router.onError(() => {})
    for (let i = 0; i < clicks; i += 1) await expect(router.push({ name: 'elsewhere' })).rejects.toThrow('dynamically imported')
    const push = vi.spyOn(router, 'push')
    builder().onSaved(SAVED.id, SAVED.revision, SAVED.name) // Save: the page names the strategy in the URL
    await flushPromises()
    off()
    expect(push).not.toHaveBeenCalled()
    expect(router.currentRoute.value.name).toBe(BUILDER)
    expect(router.currentRoute.value.query).toEqual({ strategy: '7' })
    noDialogs()
  })
})
