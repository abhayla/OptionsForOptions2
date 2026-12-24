// REQ-154 (issue 751), the defects an independent check found in the kept unsaved strategy: one kept draft per subject ('new' or a
// saved strategy), so nothing deletes or overwrites a subject the user did not act on (REQ-154 AC-2, AC-4; ADR-339, PROPOSED);
// ADR-328 (2) (a replacing link asks first); ADR-329 (3) (Add Selected adds). The server below keeps drafts as the real route does.
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import { createMemoryHistory, createRouter, createWebHistory } from 'vue-router'
import { createPinia, setActivePinia } from 'pinia'
import REAL_BOOK from './fixtures/paper-book-63.json'
import { legacy } from './_paperList'

const calls = []
let answers = {}
const server = { drafts: new Map(), clock: 0, failDeletes: 0 }
const subjectOf = (body) => String(body.paper_id ?? body.strategy_id ?? 'new')
function draftRoute(method, url, body) {
  const q = new URL(url, 'http://x').searchParams
  const subject = method === 'PUT' ? subjectOf(body) : q.get('subject')
  if (method === 'GET') {
    const rows = [...server.drafts.entries()].filter(([, r]) => r.body !== null).sort((a, b) => b[1].at - a[1].at)
    const row = subject === null ? rows[0]?.[1] : server.drafts.get(subject)
    return Promise.resolve({ data: row?.body ? { state: 'stored', draft: JSON.parse(JSON.stringify(row.body)) } : { state: 'none' } })
  }
  if (method === 'DELETE' && server.failDeletes > 0) { server.failDeletes -= 1; return Promise.reject(new Error('down')) }
  if (!q.get('writer')) { // a write naming no writer: the one-row store this replaces, where any write reaches the one kept draft
    server.drafts.clear()
    if (method === 'PUT') server.drafts.set(subject, { body, at: ++server.clock, writers: {} })
    return Promise.resolve({ data: { state: 'stored' } })
  }
  const row = server.drafts.get(subject) ?? { writers: {} }
  const writer = q.get('writer')
  if (Number(q.get('seq')) > (row.writers[writer] ?? 0)) {
    server.drafts.set(subject, { body: method === 'PUT' ? JSON.parse(JSON.stringify(body)) : null, at: ++server.clock, writers: { ...row.writers, [writer]: Number(q.get('seq')) } })
  }
  return Promise.resolve({ data: { state: 'stored' } })
}
vi.mock('@/services/api', async (importActual) => {
  const actual = await importActual()
  const respond = (method, url, body) => {
    calls.push({ method, url, body })
    if (url.startsWith('/builder/draft')) return draftRoute(method, url, body)
    const a = answers[`${method} ${url}`] ?? legacy(answers, method, url)
    if ((a === undefined || a === null) && url.startsWith('/paper/strategies/')) return Promise.reject({ status: 404 })
    if (a === undefined || a === null) return Promise.reject(new Error(`unmocked ${method} ${url}`))
    return typeof a === 'function' ? a(body) : Promise.resolve({ data: a })
  }
  return { ...actual, default: { get: (u) => respond('GET', u), post: (u, b) => respond('POST', u, b), put: (u, b) => respond('PUT', u, b), patch: (u, b) => respond('PATCH', u, b), delete: (u) => respond('DELETE', u) } }
})
import { settingsData } from './helpers/servedLots'
import StrategyBuilderPage from '@/pages/StrategyBuilderPage.vue'
import { draftSettled } from '@/lib/builderDraft'
import { useChainSelection } from '@/stores/chainSelection'
import real from './fixtures/outcome-condor.json'

const t = (w, id) => w.find(`[data-testid="${id}"]`)
const rows = (w) => w.findAll('[data-testid="leg-row"]')
const token = (l) => Number(l.instrument_id.split(':')[1])
const savedLeg = (l) => ({ contract_id: token(l), contract_state: 'live', exchange_segment: 'NSE_FO', exchange_token: token(l), instrument: l.instrument, strike: l.strike,
  expiry: l.expiry, action: l.action, quantity: l.quantity, planned_entry: l.planned_entry, captured_at: l.captured_at, entry_source: 'captured' })
const SAVED = (id, revision = 3) => ({ id, name: `"S${id}"`, status: 'draft', revision, definition: { underlying: 'NIFTY', legs: real.legs.map(savedLeg) } })
const EXPIRY = real.legs[0].expiry
const contractsOf = (legs) => legs.map((l) => ({ contract_id: l.contract_id ?? token(l), exchange_segment: 'NSE_FO', exchange_token: l.contract_id ?? token(l),
  instrument_type: l.instrument, expiry: l.expiry, strike: l.strike, lot_size: l.lot_size ?? 65, symbol: `NIFTY${l.strike}${l.instrument}` }))
const keptLeg = (l, over = {}) => ({ underlying: 'NIFTY', instrument_id: l.instrument_id, contract_id: token(l), symbol: l.symbol, expiry: l.expiry,
  instrument_type: l.instrument, strike: l.strike, lot_size: l.lot_size, action: l.action, lots: l.lots, base_lots: null, included: true,
  planned_entry: l.planned_entry, captured_at: l.captured_at, close_at: null, typed: false, source: null, reason_code: null, not_live: false, fill: false, ...over })
const draft = (over = {}) => ({ legs: real.legs.map((l) => keptLeg(l)), strategy_id: null, strategy_revision: null, paper_id: null, net_key: null,
  view: 'at_expiry', range_start: null, range_end: null, payoff_step: null, target_level: null, target_at: null, include_booked: true, link: null, ...over })
const keep = (body) => server.drafts.set(subjectOf(body), { body, at: ++server.clock, writers: {} })
const kept = (subject) => server.drafts.get(subject)?.body ?? null
const lotsKept = (subject) => kept(subject)?.legs.map((l) => l.lots) ?? null
const linkOf = (legs) => JSON.stringify({ underlying: 'NIFTY', legs: legs.map((l) => ({ instrument_id: l.instrument_id, action: l.action, lots: l.lots, planned_entry: l.planned_entry, captured_at: l.captured_at })) })
const CHANGED = 'The strategy changed while you were away. Your unsaved edits were not restored.'
const BOOK = { ...REAL_BOOK, strategy_id: 86, name: '"IC"' }
const bookContracts = contractsOf(BOOK.positions.map((p) => ({ ...p, lot_size: 65 })))

const mounted = []
beforeEach(() => {
  setActivePinia(createPinia())
  calls.length = 0
  server.drafts.clear()
  server.failDeletes = 0
  window.history.replaceState(null, '', '/')
  answers = {
    'GET /strategies': { strategies: [] }, 'GET /strategies/7': SAVED(7), 'GET /strategies/8': SAVED(8),
    [`GET /catalogue/NIFTY/contracts?expiry=${EXPIRY}`]: { underlying: 'NIFTY', contracts: contractsOf(real.legs) },
    'POST /strategies/outcome': real, 'POST /strategies/leg-edit': () => new Promise(() => {}),
    'GET /settings': settingsData({ 'other.undo_clear_all_seconds': '10' }), 'GET /builder/settings': { state: 'none' },
  }
})
afterEach(() => { while (mounted.length) mounted.pop().unmount(); document.body.innerHTML = '' })

const settle = async () => { for (let i = 0; i < 3; i++) { await flushPromises(); await draftSettled() } }
async function openBuilder(query = {}, { state, web = false } = {}) {
  const router = createRouter({ history: web ? createWebHistory() : createMemoryHistory(), routes: [
    { path: '/strategy/builder', name: 'strategy-builder-screen', component: StrategyBuilderPage },
    { path: '/elsewhere', name: 'elsewhere', component: { template: '<p />' } },
    { path: '/', name: 'home', component: { template: '<p />' } },
  ] })
  await router.push({ path: '/strategy/builder', query, ...(state ? { state } : {}) })
  const w = mount({ template: '<router-view />' }, { global: { plugins: [router], stubs: { PayoffChart: true } }, attachTo: document.body })
  mounted.push(w)
  await settle()
  return { w, router, page: () => w.findComponent(StrategyBuilderPage).vm.$.setupState }
}
const draftWrites = () => calls.filter((c) => c.url.startsWith('/builder/draft') && c.method !== 'GET')
const clearAll = async (w) => { await t(w, 'clear-all-legs').trigger('click'); await t(w, 'clear-confirm-yes').trigger('click'); await settle() }
const NEW_TWO = () => draft({ legs: real.legs.slice(0, 2).map((l) => keptLeg(l, { lots: 5 })) })

describe('finding 1: a cancelled Exit dialog writes and deletes nothing', () => {
  beforeEach(() => {
    answers['GET /paper/strategies/86'] = BOOK
    answers['GET /catalogue/NIFTY/contracts?expiry=2026-11-03'] = { underlying: 'NIFTY', contracts: bookContracts }
    answers['POST /strategies/outcome'] = () => new Promise(() => {})
  })
  it.each(['exitAll', 'exitOne'])('%s then Cancel leaves the unsaved condor alone', async (how) => {
    keep(draft())
    const { page } = await openBuilder({ strategy: '86' })
    calls.length = 0
    const held = page().paper.net[0]
    if (how === 'exitAll') page().exitAllPaper()
    else page().exitPaper(held.contract_id, held.lots)
    await settle()
    expect(page().paperDialog).toBe(true)
    page().userCancelPaperDialog()
    await settle()
    expect(draftWrites()).toEqual([])
    expect(lotsKept('new')).toEqual(real.legs.map((l) => l.lots))
  })
})

describe('findings 1 and 3: one kept draft per subject', () => {
  it('?strategy=7 restores 7, the bare builder restores the one written last', async () => {
    keep(draft({ strategy_id: 7, strategy_revision: 3, legs: real.legs.slice(1).map((l) => keptLeg(l)) }))
    keep(NEW_TWO())
    expect(rows((await openBuilder({ strategy: '7' })).w)).toHaveLength(3)
    mounted.pop().unmount()
    keep(NEW_TWO())
    expect(rows((await openBuilder()).w)).toHaveLength(2)
  })
  it('Clear all on a saved strategy drops only its own draft', async () => {
    keep(NEW_TWO())
    keep(draft({ strategy_id: 8, strategy_revision: 3 }))
    const { w } = await openBuilder({ strategy: '7' })
    await clearAll(w)
    expect(lotsKept('new')).toEqual([5, 5])
    expect(kept('8')).not.toBe(null)
  })
  it('an edit of a saved strategy, then Save, never touches the new one', async () => {
    keep(NEW_TWO())
    const { w, page } = await openBuilder({ strategy: '7' })
    await t(w, 'remove-leg').trigger('click')
    await settle()
    expect(kept('7').legs).toHaveLength(3)
    w.findComponent({ name: 'SaveDraftBar' }).vm.$emit('saved', 7, 4, 'S7', page().legs)
    await settle()
    expect(kept('7')).toBe(null)
    expect(lotsKept('new')).toEqual([5, 5])
  })
  it('Save As of an untouched saved strategy keeps the unsaved new one', async () => {
    keep(NEW_TWO())
    const { w } = await openBuilder({ strategy: '7' })
    w.findComponent({ name: 'SaveDraftBar' }).vm.$emit('stored', '7')
    await settle()
    expect(lotsKept('new')).toEqual([5, 5])
  })
  it('"Leave" on a saved strategy drops only its own draft', async () => {
    keep(NEW_TWO())
    const { w, router } = await openBuilder({ strategy: '7' })
    await t(w, 'remove-leg').trigger('click')
    await settle()
    router.push('/elsewhere')
    await flushPromises()
    w.findComponent({ name: 'LeaveBuilderDialog' }).props('leave').leave()
    await settle()
    expect(kept('7')).toBe(null)
    expect(lotsKept('new')).toEqual([5, 5])
  })
  it('deleting the open saved strategy does not overwrite the unsaved new one', async () => {
    keep(NEW_TWO())
    const { w } = await openBuilder({ strategy: '7' })
    w.findComponent({ name: 'SaveDraftBar' }).vm.$emit('deleted', 7)
    await settle()
    expect(lotsKept('new')).toEqual([5, 5])
  })
})

describe('finding 2: Add Selected in a fresh tab adds to the kept legs', () => {
  const ticked = () => linkOf([{ ...real.legs[0], action: real.legs[0].action, lots: 7 }])
  it('after F5 / in a new tab the ticked leg is added, never alone', async () => {
    keep(draft({ legs: real.legs.slice(1).map((l) => keptLeg(l)) }))
    const { w } = await openBuilder({ draft: ticked() }, { web: true, state: { addEntry: 'a-1' } })
    expect(rows(w)).toHaveLength(4)
    expect(kept('new').legs).toHaveLength(4)
  })
  it('added to the legs of the saved strategy edited last, under its own subject', async () => {
    keep(NEW_TWO())
    keep(draft({ strategy_id: 7, strategy_revision: 3, legs: real.legs.slice(1).map((l) => keptLeg(l)) }))
    const { w } = await openBuilder({ draft: ticked() }, { web: true, state: { addEntry: 'a-2' } })
    expect(rows(w)).toHaveLength(4)
    expect(kept('7').legs).toHaveLength(4)
    expect(lotsKept('new')).toEqual([5, 5])
  })
  it('a reload of the builder afterwards does not add them twice', async () => {
    keep(draft({ legs: real.legs.slice(1).map((l) => keptLeg(l)) }))
    await openBuilder({ draft: ticked() }, { web: true, state: { addEntry: 'a-3' } })
    mounted.pop().unmount()
    expect(rows((await openBuilder({ draft: ticked() }, { web: true, state: { addEntry: 'a-3' } })).w)).toHaveLength(4)
  })
  it('an add that is refused keeps the kept legs and the chain ticks (ADR-330 (20))', async () => {
    keep(draft({ legs: real.legs.slice(1).map((l) => keptLeg(l, { underlying: 'SENSEX', expiry: null })) }))
    const link = ticked()
    const chain = useChainSelection()
    chain.entries = [{}]
    chain.draftOf = () => JSON.parse(link)
    const cleared = vi.spyOn(chain, 'clear').mockImplementation(() => {})
    const { w } = await openBuilder({ draft: link }, { web: true, state: { addEntry: 'a-4' } })
    expect(rows(w)).toHaveLength(3)
    expect(w.text()).toContain('Nothing was added.')
    expect(cleared).not.toHaveBeenCalled()
  })
  it('any other link over kept new legs asks; Cancel keeps them and writes nothing', async () => {
    keep(NEW_TWO())
    const { w, router } = await openBuilder({ draft: ticked() })
    expect(document.body.textContent).toContain('Replace the 2 legs in the builder?')
    expect(draftWrites()).toEqual([])
    document.querySelector('[data-testid="draft-replace-cancel"]').click()
    await settle()
    expect(rows(w)).toHaveLength(2)
    expect(lotsKept('new')).toEqual([5, 5])
    expect(router.currentRoute.value.query.draft).toBeUndefined()
  })
  it('Replace takes the link', async () => {
    keep(NEW_TWO())
    const { w } = await openBuilder({ draft: ticked() })
    document.querySelector('[data-testid="draft-replace-yes"]').click()
    await settle()
    expect(rows(w)).toHaveLength(1)
    expect(lotsKept('new')).toEqual([7])
  })
})

describe('finding 4: every write names its writer and an increasing counter', () => {
  it('PUT and DELETE carry both', async () => {
    const { w } = await openBuilder({ strategy: '7' })
    await t(w, 'remove-leg').trigger('click')
    await settle()
    await clearAll(w)
    const sent = draftWrites().map((c) => new URL(c.url, 'http://x').searchParams)
    expect(sent.map((q) => q.get('writer'))).toEqual(sent.map(() => sent[0].get('writer')))
    expect(sent[0].get('writer')).toMatch(/^[A-Za-z0-9-]{8,64}$/)
    const seqs = sent.map((q) => Number(q.get('seq')))
    expect(seqs.every((n, i) => n > (seqs[i - 1] ?? 0))).toBe(true)
  })
})

describe('finding 5: a failed removal is said and tried again', () => {
  afterEach(() => { vi.useRealTimers() })
  it('the sentence shows, the DELETE is retried, then the sentence goes', async () => {
    keep(NEW_TWO())
    const { w } = await openBuilder()
    vi.useFakeTimers()
    server.failDeletes = 1
    await t(w, 'clear-all-legs').trigger('click')
    await t(w, 'clear-confirm-yes').trigger('click')
    await flushPromises()
    expect(t(w, 'draft-not-removed').text()).toBe('The kept copy of these legs could not be removed yet, so they may come back after a reload. Trying again.')
    await vi.advanceTimersByTimeAsync(2500)
    await flushPromises()
    expect(kept('new')).toBe(null)
    expect(t(w, 'draft-not-removed').exists()).toBe(false)
  })
})

describe('finding 6: Clear all on a ?draft= link stays cleared', () => {
  it('the link leaves the URL, so a reload opens empty', async () => {
    const link = linkOf(real.legs)
    const { w, router } = await openBuilder({ draft: link })
    await clearAll(w)
    expect(router.currentRoute.value.query.draft).toBeUndefined()
    mounted.pop().unmount()
    expect(rows((await openBuilder(router.currentRoute.value.query)).w)).toHaveLength(0)
  })
})

describe('finding 7: a stale draft is said once, then dropped', () => {
  it.each([[{}], [{ strategy: '7' }]])('%j: the note shows once and the next open has none', async (query) => {
    keep(NEW_TWO())
    keep(draft({ strategy_id: 7, strategy_revision: 2 }))
    expect(t((await openBuilder(query)).w, 'drafts-restore-note').text()).toBe(CHANGED)
    mounted.pop().unmount()
    const again = await openBuilder()
    expect(t(again.w, 'drafts-restore-note').exists()).toBe(false)
    expect(rows(again.w)).toHaveLength(2)
  })
})
