// ADR-329 (2), ADR-330 (22) on the REAL path (owner re-test D-N11, 26 Nov 2026): the real page in the app's own route table (src/router/routes.js),
// the recorded strategy-63 book (tests/fixtures/paper/strategy-63-roll.json), navigation to the account menu's real Settings route name.
// The older leave-builder-adr329.test.js drove a hand-built Harness with a hand-built snapshot, so it never ran the page's own snapshot().
// N-37 (same re-test): after the Option Chain trip and Back, no leg's price line reads "Your price, typed ..." for a price nobody typed.
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import { h } from 'vue'
import { createMemoryHistory, createRouter, loadRouteLocation, RouterView } from 'vue-router'
import { createPinia, setActivePinia } from 'pinia'
import { settingsData } from './helpers/servedLots'

const answers = {}
vi.mock('@/services/api', async (importActual) => {
  const actual = await importActual()
  const respond = (method, url) => {
    const a = answers[`${method} ${url}`]
    if (a === undefined && url === '/settings') return Promise.resolve({ data: settingsData() })
    if (a === undefined && url.startsWith('/catalogue/') && url.endsWith('/expiries')) return Promise.resolve({ data: { expiries: ['2026-11-03'] } })
    if (a === undefined) return Promise.reject(new Error(`unmocked ${method} ${url}`))
    return typeof a === 'function' ? a() : Promise.resolve({ data: a })
  }
  return { ...actual, default: { get: (u) => respond('GET', u), post: (u) => respond('POST', u), put: (u) => respond('PUT', u) } }
})
import { routes } from '@/router/routes'
import StrategyBuilderPage from '@/pages/StrategyBuilderPage.vue'
import { useBuilderHold } from '@/stores/builderHold'
import BOOK from '../../tests/fixtures/paper/strategy-63-roll.json'

class FakeSocket {
  static all = []
  constructor(url) { this.url = url; this.sent = []; this.readyState = 0; FakeSocket.all.push(this) }
  send(text) { this.sent.push(text) }
  close() { this.readyState = 3 }
}
const t = (w, id) => w.find(`[data-testid="${id}"]`)
const catalogue = { underlying: 'NIFTY', contracts: BOOK.positions.map((p) => ({ contract_id: p.contract_id, exchange_segment: 'NSE_FO', exchange_token: p.contract_id,
  instrument_type: p.instrument, expiry: p.expiry, strike: p.strike, lot_size: 65, symbol: `N${p.strike}${p.instrument}` })) }
let router
let w
const builder = () => w.findComponent(StrategyBuilderPage).vm.$.setupState

beforeEach(() => {
  setActivePinia(createPinia())
  FakeSocket.all = []
  vi.stubGlobal('WebSocket', FakeSocket)
  for (const k of Object.keys(answers)) delete answers[k]
  Object.assign(answers, { 'GET /strategies': { strategies: [] }, 'GET /paper/strategies/63': BOOK, 'GET /catalogue/NIFTY/contracts?expiry=2026-11-03': catalogue,
    'POST /strategies/outcome': () => new Promise(() => {}), 'POST /strategies/leg-edit': () => new Promise(() => {}) })
})
afterEach(() => { w?.unmount(); vi.unstubAllGlobals() })

async function openBuilder(query) {
  router = createRouter({ history: createMemoryHistory(), routes })
  await router.push({ name: 'strategies-strategy-builder', query })
  await loadRouteLocation(router.resolve({ name: 'settings-profile' })) // already downloaded: the question opens at once (issue 960 downloads first)
  w = mount({ render: () => h(RouterView) }, { global: { plugins: [router], stubs: { PayoffChart: true } } })
  await flushPromises()
  await flushPromises()
}

describe('D-N11 the leave question on the real path', () => {
  it('N11a running trade 63, one leg binned, account menu > Settings: "The 1 pending change will be lost."', async () => {
    await openBuilder({ strategy: '63' })
    expect(builder().paper).not.toBeNull()
    await w.findAll('[data-testid="remove-leg"]')[0].trigger('click') // the bin, as the owner pressed it
    await flushPromises()
    expect(builder().pendingOrders).toHaveLength(1)
    const nav = router.push({ name: 'settings-profile' })
    await flushPromises()
    expect(t(w, 'leave-question').text()).toBe('Leave the builder? The 1 pending change will be lost.')
    await t(w, 'leave-stay').trigger('click')
    await nav
    expect(router.currentRoute.value.name).toBe('strategies-strategy-builder')
  })

  it('N11c the decision is the page\'s Drafts state, not a book field: a book reply without strategy_id still reads "pending change"', async () => {
    await openBuilder({ strategy: '63' })
    await w.findAll('[data-testid="remove-leg"]')[0].trigger('click')
    await flushPromises()
    const { strategy_id: _gone, ...bookWithoutId } = builder().paper.book // a refresh reply replaces the book (onBook); whatever it carries, the page is still in Drafts Mode
    builder().paper = { ...builder().paper, book: bookWithoutId }
    const nav = router.push({ name: 'settings-profile' })
    await flushPromises()
    expect(t(w, 'leave-question').text()).toBe('Leave the builder? The 1 pending change will be lost.')
    await t(w, 'leave-stay').trigger('click')
    await nav
  })

  it('N11b a new unsaved strategy with 3 legs keeps "The 3 unsaved legs will be lost."', async () => {
    const legs = BOOK.positions.filter((p) => p.average).slice(0, 3).map((p) => ({ instrument_id: `NSE_FO:${p.contract_id}`, action: 'BUY', lots: 1, planned_entry: p.average, captured_at: p.price_at }))
    await openBuilder({ draft: JSON.stringify({ underlying: 'NIFTY', legs }) })
    expect(builder().legs).toHaveLength(3)
    const nav = router.push({ name: 'settings-profile' })
    await flushPromises()
    expect(t(w, 'leave-question').text()).toBe('Leave the builder? The 3 unsaved legs will be lost.')
    await t(w, 'leave-stay').trigger('click')
    await nav
  })
})

describe('issue 918: every leg of a running trade staged for removal', () => {
  async function binAll() {
    await openBuilder({ strategy: '63' })
    while (w.findAll('[data-testid="remove-leg"]').length) {
      await w.findAll('[data-testid="remove-leg"]')[0].trigger('click')
      await flushPromises()
    }
    expect(builder().legs).toHaveLength(0)
    return builder().pendingOrders.length
  }
  const question = (n) => `Leave the builder? The ${n} pending change${n === 1 ? '' : 's'} will be lost.`

  it('the builder asks about the pending changes, never an unsaved leg', async () => {
    const n = await binAll()
    expect(n).toBeGreaterThan(0)
    const nav = router.push({ name: 'settings-profile' })
    await flushPromises()
    expect(t(w, 'leave-question').text()).toBe(question(n))
    await t(w, 'leave-stay').trigger('click')
    await nav
  })

  it('after the Option Chain trip and Back the removal is still staged, and the chain page counts the changes', async () => {
    const n = await binAll()
    await router.push({ name: 'market-option-chain' })
    await flushPromises()
    const nav = router.push({ name: 'settings-profile' })
    await flushPromises()
    expect(t(w, 'leave-question').text()).toBe(question(n))
    await t(w, 'leave-stay').trigger('click')
    await nav
    router.back()
    await flushPromises()
    await flushPromises()
    expect(builder().legs).toHaveLength(0)
    expect(builder().pendingOrders).toHaveLength(n)
  })

  it('a running trade with nothing staged is not asked about on the chain page', async () => {
    await openBuilder({ strategy: '63' })
    await router.push({ name: 'market-option-chain' })
    await flushPromises()
    await router.push({ name: 'settings-profile' })
    expect(router.currentRoute.value.name).toBe('settings-profile')
  })
})

describe('unknown never means nothing: a running trade with a change that cannot be counted still asks', () => {
  const UNKNOWN = 'Leave the builder? The unsaved changes will be lost.'
  const changes = {
    'a new leg not yet resolved to a contract': (legs) => [...legs, { ...legs[0], id: 'new-1', contract_id: undefined }],
    'a leg whose lot size cannot be read': (legs) => legs.map((l, i) => (i ? l : { ...l, lot_size: null })),
    'a held leg whose price was changed, with no order staged': (legs) => legs.map((l, i) => (i ? l : { ...l, planned_entry: '1.05' })),
  }
  async function change(name) {
    await openBuilder({ strategy: '63' })
    builder().legs = changes[name](builder().legs)
    await flushPromises()
  }
  async function asks() {
    const nav = router.push({ name: 'settings-profile' })
    await flushPromises()
    expect(t(w, 'leave-question').text()).toBe(UNKNOWN)
    await t(w, 'leave-stay').trigger('click')
    await nav
  }
  it.each(Object.keys(changes))('%s: the builder asks', async (name) => {
    await change(name)
    await asks()
    expect(router.currentRoute.value.name).toBe('strategies-strategy-builder')
  })
  it.each(Object.keys(changes))('%s: the Option Chain page asks too and keeps the hold on Stay', async (name) => {
    await change(name)
    await router.push({ name: 'market-option-chain' })
    await flushPromises()
    await asks()
    expect(router.currentRoute.value.name).toBe('market-option-chain')
    expect(useBuilderHold().held).not.toBeNull()
  })
  it('every leg removed while the orders cannot be read is still held and asked about', () => {
    const hold = useBuilderHold()
    hold.hold({ legs: [], paperId: 63, pendingCount: null })
    expect(hold.held).not.toBeNull()
    expect(hold.count).toBeNull()
  })
})

describe('a running trade keeps its own index when every leg is staged for removal', () => {
  const SENSEX_BOOK = { ...BOOK, underlying: 'SENSEX' }
  async function binAllSensex() {
    Object.assign(answers, { 'GET /paper/strategies/63': SENSEX_BOOK, 'GET /catalogue/SENSEX/contracts?expiry=2026-11-03': { ...catalogue, underlying: 'SENSEX' } })
    await openBuilder({ strategy: '63' })
    expect(builder().paper).not.toBeNull()
    while (w.findAll('[data-testid="remove-leg"]').length) {
      await w.findAll('[data-testid="remove-leg"]')[0].trigger('click')
      await flushPromises()
    }
  }
  it('the builder names SENSEX, offers no index choice, and the leg picker stays on SENSEX, locked', async () => {
    await binAllSensex()
    expect(t(w, 'underlying-name').text()).toBe('SENSEX')
    expect(t(w, 'underlying-select').exists()).toBe(false)
    const picker = w.findComponent({ name: 'LegPicker' })
    expect(picker.props('tradeUnderlying')).toBe('SENSEX')
    expect(picker.find('[data-testid="pick-underlying"]').attributes('disabled')).toBeDefined()
    expect(picker.find('[data-testid="pick-underlying"]').element.value).toBe('SENSEX')
  })
  it('ticked NIFTY contracts are refused: nothing is added and the sentence says why', async () => {
    await binAllSensex()
    const p = BOOK.positions.find((x) => x.average)
    await router.push({ name: 'market-option-chain' })
    await flushPromises()
    await router.push({ name: 'strategies-strategy-builder', query: { draft: JSON.stringify({ underlying: 'NIFTY', legs: [{ instrument_id: 'NSE_FO:1', action: 'BUY', lots: 1, planned_entry: p.average, captured_at: p.price_at }] }) } })
    await flushPromises()
    await flushPromises()
    expect(builder().legs).toHaveLength(0)
    expect(w.text()).toContain('These contracts are on NIFTY; the legs in the builder are on SENSEX. Nothing was added.')
  })
})

describe('N-37 a restored edit keeps the paper fills as they were: nothing reads "Your price, typed"', () => {
  const lines = () => w.findAll('[data-testid="leg-row"]').map((r) => r.text())
  it('N37 remove one leg, Option Chain, Back; the book is read again with newer price times: no typed line, the price lines equal the ones before the trip', async () => {
    await openBuilder({ strategy: '63' })
    await w.findAll('[data-testid="remove-leg"]')[0].trigger('click')
    await flushPromises()
    expect(w.findAll('[data-testid="leg-typed-line"]')).toHaveLength(0)
    const before = lines()
    const edited = builder().legs.map((l) => `${l.action} ${l.contract_id} ${l.lots}`)
    await router.push({ name: 'market-option-chain' })
    await flushPromises()
    // the book answers again a moment later: the same positions, each priced at a newer quote time (as the live book does)
    answers['GET /paper/strategies/63'] = { ...BOOK, positions: BOOK.positions.map((p) => (p.price_at ? { ...p, price_at: p.price_at.replace(/:(\d\d)\+/, ':59+') } : p)) }
    router.back()
    await flushPromises()
    await flushPromises()
    expect(builder().legs.map((l) => `${l.action} ${l.contract_id} ${l.lots}`)).toEqual(edited)
    expect(builder().pendingOrders).toHaveLength(1)
    expect(w.findAll('[data-testid="leg-typed-line"]')).toHaveLength(0)
    expect(w.text()).not.toContain('Your price, typed')
    expect(lines()).toEqual(before)
  })
})
