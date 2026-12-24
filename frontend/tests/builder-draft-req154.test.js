// REQ-154 (issue 751) and REQ-138 AC-2 (issue 750): the builder's unsaved strategy and its Lots / Quantity choice are kept on
// the server. Spec basis: REQ-154 AC-1 (restored after a reload), AC-2 (kept until save or Clear), AC-3 (live prices never
// stored), AC-4 (restoring never changes a saved strategy; an unreadable draft says so); ADR-329 (the changed-while-away line);
// ADR-339 (PROPOSED).
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import { createMemoryHistory, createRouter } from 'vue-router'
import { createPinia, setActivePinia } from 'pinia'

const calls = []
let answers = {}
vi.mock('@/services/api', async (importActual) => {
  const actual = await importActual()
  const respond = (method, url, body) => {
    calls.push({ method, url: url.startsWith('/builder/draft') ? '/builder/draft' : url, body })
    const a = answers[`${method} ${url.startsWith('/builder/draft') ? '/builder/draft' : url}`]
    if (a === undefined && url.startsWith('/paper/strategies/')) return Promise.reject({ status: 404 })
    if (a === undefined && url === '/settings') return Promise.resolve({ data: settingsData() })
    if (a === undefined) return Promise.reject(new Error(`unmocked ${method} ${url}`))
    return typeof a === 'function' ? a(body) : Promise.resolve({ data: a })
  }
  return { ...actual, default: { get: (u) => respond('GET', u), post: (u, b) => respond('POST', u, b), put: (u, b) => respond('PUT', u, b), delete: (u) => respond('DELETE', u) } }
})
import { settingsData } from './helpers/servedLots'
import StrategyBuilderPage from '@/pages/StrategyBuilderPage.vue'
import { draftSettled, linkMark, toDraftBody, verifyKeptLegs } from '@/lib/builderDraft'
import { DEFAULT_CHOICE } from '@/lib/scenarioChoice'
import real from './fixtures/outcome-condor.json'

const t = (w, id) => w.find(`[data-testid="${id}"]`)
const rows = (w) => w.findAll('[data-testid="leg-row"]')
const token = (l) => Number(l.instrument_id.split(':')[1])
const savedLeg = (l) => ({ contract_id: token(l), contract_state: 'live', exchange_segment: 'NSE_FO', exchange_token: token(l), instrument: l.instrument, strike: l.strike,
  expiry: l.expiry, action: l.action, quantity: l.quantity, planned_entry: l.planned_entry, captured_at: l.captured_at, entry_source: 'captured' })
const SAVED = (revision = 3) => ({ id: 7, name: '"NIFTY Oct condor"', status: 'draft', revision, definition: { underlying: 'NIFTY', legs: real.legs.map(savedLeg) } })
const CATALOGUE = { underlying: 'NIFTY', contracts: real.legs.map((l) => ({ contract_id: token(l), exchange_segment: 'NSE_FO', exchange_token: token(l),
  instrument_type: l.instrument, expiry: l.expiry, strike: l.strike, lot_size: l.lot_size, symbol: l.symbol })) }
const EXPIRY = real.legs[0].expiry
const keptLeg = (l, over = {}) => ({ underlying: 'NIFTY', instrument_id: l.instrument_id, contract_id: token(l), symbol: l.symbol, expiry: l.expiry,
  instrument_type: l.instrument, strike: l.strike, lot_size: l.lot_size, action: l.action, lots: l.lots, base_lots: null, included: true,
  planned_entry: l.planned_entry, captured_at: l.captured_at, close_at: null, typed: false, source: null, reason_code: null, not_live: false, fill: false, ...over })
const draft = (over = {}) => ({ legs: real.legs.slice(1).map((l) => keptLeg(l)), strategy_id: 7, strategy_revision: 3, paper_id: null, net_key: null,
  view: 'at_expiry', range_start: null, range_end: null, payoff_step: null, target_level: null, target_at: null, include_booked: true, link: null, ...over })
const stored = (over) => ({ state: 'stored', reason: null, draft: draft(over) })
const writes = () => calls.filter((c) => c.url === '/builder/draft' && c.method !== 'GET')
const strategyWrites = () => calls.filter((c) => c.method !== 'GET' && /^\/(strategies(\/\d+)?|paper\/.*)$/.test(c.url))
const CHANGED = 'The strategy changed while you were away. Your unsaved edits were not restored.'

beforeEach(() => {
  setActivePinia(createPinia())
  calls.length = 0
  answers = {
    'GET /strategies': { strategies: [] }, 'GET /strategies/7': SAVED(), [`GET /catalogue/NIFTY/contracts?expiry=${EXPIRY}`]: CATALOGUE,
    'POST /strategies/outcome': real, 'POST /strategies/leg-edit': () => new Promise(() => {}),
    'GET /settings': settingsData({ 'other.undo_clear_all_seconds': '10' }),
    'GET /builder/draft': { state: 'none' }, 'PUT /builder/draft': { state: 'stored' }, 'DELETE /builder/draft': { state: 'none' },
    'GET /builder/settings': { state: 'none' }, 'PUT /builder/settings': { state: 'stored' },
  }
})
async function openBuilder(query = {}) {
  const router = createRouter({ history: createMemoryHistory(), routes: [
    { path: '/strategy/builder', name: 'strategy-builder-screen', component: StrategyBuilderPage },
    { path: '/elsewhere', name: 'elsewhere', component: { template: '<p />' } },
    { path: '/strategies/my-strategies', name: 'mine', component: { template: '<p />' } },
  ] })
  await router.push({ name: 'strategy-builder-screen', query })
  const w = mount({ template: '<router-view />' }, { global: { plugins: [router], stubs: { PayoffChart: true } } })
  await flushPromises()
  await draftSettled()
  return { w, router }
}
const settle = async () => { await flushPromises(); await draftSettled(); await flushPromises() }
const removeFirst = async (w) => { await t(w, 'remove-leg').trigger('click'); await settle() }

describe('REQ-154: what is sent', () => {
  it('carries only the user choices: no live price and no computed figure, whatever the page leg holds', () => {
    const leg = { id: 'x', ...keptLeg(real.legs[0]), ltp: '120.55', ltp_display: '120.55', planned_entry_display: '39.00', quantity: 65, days_to_expiry: 3, hedge: true, block: {}, price_reason: 'x', replaced_note: 'y' }
    const body = toDraftBody({ legs: [leg], choice: DEFAULT_CHOICE })
    expect(Object.keys(body.legs[0]).sort()).toEqual(['action', 'base_lots', 'captured_at', 'close_at', 'contract_id', 'expiry', 'fill', 'included', 'instrument_id',
      'instrument_type', 'lot_size', 'lots', 'not_live', 'planned_entry', 'reason_code', 'source', 'strike', 'symbol', 'typed', 'underlying'])
    expect(JSON.stringify(body)).not.toMatch(/ltp|120\.55|_display|quantity|hedge/)
  })
  it('an edit of a saved strategy is written at once, naming the strategy by id and revision only', async () => {
    const { w } = await openBuilder({ strategy: '7' })
    expect(writes()).toEqual([]) // opening a saved strategy keeps nothing
    await removeFirst(w)
    const last = writes().at(-1)
    expect(last.method).toBe('PUT')
    expect([last.body.strategy_id, last.body.strategy_revision, last.body.legs.length]).toEqual([7, 3, 3])
    expect(JSON.stringify(last.body)).not.toContain('condor')
  })
})

describe('REQ-154: when the kept copy is deleted', () => {
  it('never on an empty mount', async () => {
    await openBuilder()
    expect(writes()).toEqual([])
  })
  it('not while the restore read is still out, and not when the draft belongs to another strategy', async () => {
    answers['GET /builder/draft'] = () => new Promise(() => {})
    await openBuilder()
    expect(writes()).toEqual([])
    calls.length = 0
    answers['GET /builder/draft'] = { data: null }
    answers['GET /builder/draft'] = stored({ strategy_id: 99 })
    const { w } = await openBuilder({ strategy: '7' })
    expect(rows(w)).toHaveLength(4)
    expect(writes()).toEqual([])
  })
  it('Clear all deletes it and Undo writes it back', async () => {
    const { w } = await openBuilder({ strategy: '7' })
    await removeFirst(w)
    await t(w, 'clear-all-legs').trigger('click')
    await t(w, 'clear-confirm-yes').trigger('click')
    await settle()
    expect(writes().at(-1).method).toBe('DELETE')
    await t(w, 'clear-undo').trigger('click')
    await settle()
    expect(writes().at(-1).method).toBe('PUT')
    expect(writes().at(-1).body.legs).toHaveLength(3)
  })
  it('a save deletes it', async () => {
    const { w } = await openBuilder({ strategy: '7' })
    await removeFirst(w)
    const page = w.findComponent(StrategyBuilderPage)
    w.findComponent({ name: 'SaveDraftBar' }).vm.$emit('saved', 7, 4, 'NIFTY Oct condor', page.vm.$.setupState.legs)
    await settle()
    expect(writes().at(-1).method).toBe('DELETE')
  })
  it('"Leave" deletes it; "Stay" does not', async () => {
    const { w, router } = await openBuilder({ strategy: '7' })
    await removeFirst(w)
    const dialog = w.findComponent({ name: 'LeaveBuilderDialog' })
    router.push('/elsewhere')
    await flushPromises()
    dialog.props('leave').stay()
    await settle()
    expect(writes().at(-1).method).toBe('PUT')
    router.push('/elsewhere')
    await flushPromises()
    dialog.props('leave').leave()
    await settle()
    expect(writes().at(-1).method).toBe('DELETE')
  })
})

describe('REQ-154: restore', () => {
  it('the kept edit of a saved strategy comes back on the same revision, and nothing is saved over the strategy', async () => {
    answers['GET /builder/draft'] = stored()
    const { w } = await openBuilder({ strategy: '7' })
    expect(rows(w)).toHaveLength(3)
    expect(t(w, 'drafts-restore-note').exists()).toBe(false)
    expect(strategyWrites()).toEqual([])
    const page = w.findComponent(StrategyBuilderPage).vm.$.setupState
    expect([page.savedId, page.openStrategy.id, page.openStrategy.revision]).toEqual([null, 7, 3])
  })
  it('with no ?strategy= too (any browser)', async () => {
    answers['GET /builder/draft'] = stored()
    const { w } = await openBuilder()
    expect(rows(w)).toHaveLength(3)
  })
  it('a newer saved revision: the saved copy is shown with the sentence, the edits are not restored, the stale copy is dropped', async () => {
    answers['GET /builder/draft'] = stored()
    answers['GET /strategies/7'] = SAVED(4)
    for (const query of [{ strategy: '7' }, {}]) {
      calls.length = 0
      const { w } = await openBuilder(query)
      expect(rows(w)).toHaveLength(4)
      expect(t(w, 'drafts-restore-note').text()).toBe(CHANGED)
      expect(writes().map((c) => c.method)).toEqual(['DELETE']) // said once, then that subject's stale copy is dropped
      expect(strategyWrites()).toEqual([])
      expect(w.findComponent(StrategyBuilderPage).vm.$.setupState.openStrategy.revision).toBe(4)
      w.unmount()
    }
  })
  it('a new strategy comes back with its what-if settings', async () => {
    answers['GET /builder/draft'] = stored({ strategy_id: null, strategy_revision: null, view: 'estimated_now', target_level: '22800' })
    const { w } = await openBuilder()
    expect(rows(w)).toHaveLength(3)
    const page = w.findComponent(StrategyBuilderPage).vm.$.setupState
    expect([page.choice.view, page.targetPick.level]).toEqual(['estimated_now', '22800'])
  })
  it('legs the user changes while the read is out are never overwritten', async () => {
    let answer
    answers['GET /builder/draft'] = () => new Promise((resolve) => { answer = resolve })
    const link = JSON.stringify({ underlying: 'NIFTY', legs: real.legs.slice(0, 2).map((l) => ({ instrument_id: l.instrument_id, action: l.action, lots: l.lots, planned_entry: l.planned_entry, captured_at: l.captured_at })) })
    const { w } = await openBuilder({ draft: link })
    await removeFirst(w)
    answer({ data: stored({ strategy_id: null, strategy_revision: null, link: linkMark(link) }) })
    await settle()
    expect(rows(w)).toHaveLength(1)
  })
  it('a ?draft= link restores only the edits made from that same link', async () => {
    const link = JSON.stringify({ underlying: 'NIFTY', legs: [{ instrument_id: real.legs[0].instrument_id, action: 'BUY', lots: 1, planned_entry: '1.00', captured_at: real.legs[0].captured_at }] })
    answers['GET /builder/draft'] = stored({ strategy_id: null, strategy_revision: null, link: linkMark(link) })
    expect(rows((await openBuilder({ draft: link })).w)).toHaveLength(3)
    answers['GET /builder/draft'] = stored({ strategy_id: null, strategy_revision: null, link: '00000000' })
    expect(rows((await openBuilder({ draft: link })).w)).toHaveLength(1)
  })
  it.each([
    ['the server cannot read it', { state: 'unreadable', reason: 'The stored copy is not in a form this version of the app can read.' }, 'The stored copy is not in a form'],
    ['the answer is not a draft', {}, 'could not get an answer'],
  ])('%s: the builder opens empty, says so with the reason, and leaves the stored row alone', async (_name, reply, reason) => {
    answers['GET /builder/draft'] = reply
    const { w } = await openBuilder()
    expect(rows(w)).toHaveLength(0)
    expect(t(w, 'drafts-restore-note').text()).toContain('Your unsaved strategy could not be restored: ')
    expect(t(w, 'drafts-restore-note').text()).toContain(reason)
    expect(writes()).toEqual([])
  })
  it('a contract no longer listed is shown as not live and never priced', async () => {
    const got = await verifyKeptLegs({ get: async () => ({ data: { contracts: CATALOGUE.contracts.slice(1) } }) }, draft().legs.concat(keptLeg(real.legs[0])))
    expect(got.map((l) => l.not_live)).toEqual([false, false, false, true])
    expect(got[3].instrument_id).toBe(null)
  })
  it('a reused exchange token is not taken for the kept contract', async () => {
    const other = CATALOGUE.contracts.map((c) => ({ ...c, contract_id: c.contract_id + 1000 }))
    const got = await verifyKeptLegs({ get: async () => ({ data: { contracts: other } }) }, [keptLeg(real.legs[0])])
    expect(got[0].not_live).toBe(true)
  })
})

describe('REQ-138 AC-2: Lots or Quantity', () => {
  it('the kept choice applies on load; a new pick is saved; no strategy is written', async () => {
    answers['GET /builder/settings'] = { state: 'stored', show_legs_as: 'quantity' }
    const { w } = await openBuilder({ strategy: '7' })
    expect(t(w, 'lots-quantity-switch').element.value).toBe('quantity')
    await t(w, 'lots-quantity-switch').setValue('lots')
    await flushPromises()
    expect(calls.filter((c) => c.method === 'PUT' && c.url === '/builder/settings').map((c) => c.body)).toEqual([{ show_legs_as: 'lots' }])
    expect(strategyWrites()).toEqual([])
  })
  it('a pick that cannot be saved is said', async () => {
    answers['PUT /builder/settings'] = () => Promise.reject(new Error('down'))
    const { w } = await openBuilder()
    await t(w, 'lots-quantity-switch').setValue('quantity')
    await flushPromises()
    expect(t(w, 'unit-not-saved').text()).toBe('This choice could not be saved for your next visit.')
  })
})
