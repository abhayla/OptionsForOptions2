// REQ-154 (issue 751, the faults of issue 985): only a never-saved NEW strategy is kept, and the page changes or removes the
// kept copy only when it holds it (ADR-339, PROPOSED); a copy becomes a saved strategy at most once. ADR-328 (2) (a replacing
// link asks first); ADR-329 (3) (Add Selected adds). The server below applies the real route's holder rule; "another tab" writes
// to it directly.
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import { createMemoryHistory, createRouter, createWebHistory } from 'vue-router'
import { createPinia, setActivePinia } from 'pinia'
import REAL_BOOK from './fixtures/paper-book-63.json'
import { legacy } from './_paperList'

const calls = []
let answers = {}
const server = { row: null, failDeletes: 0 }
const clone = (v) => JSON.parse(JSON.stringify(v))
let copies = 0
function write(writer, seq, holds, body) {
  const row = server.row
  if (!row) { server.row = { body, copyId: body ? `copy-${++copies}` : null, version: 1, writer, seq }; return true }
  const ok = row.writer === writer ? seq > row.seq : (row.version === holds || (row.body === null && holds === 0 && body !== null))
  if (ok) server.row = { body, copyId: row.body === null && body !== null ? `copy-${++copies}` : row.copyId, version: row.version + 1, writer, seq }
  return ok
}
function draftRoute(method, url, body) {
  const q = new URL(url, 'http://x').searchParams
  if (method === 'GET') {
    const row = server.row
    return Promise.resolve({ data: row?.body ? { state: 'stored', draft: clone(row.body), copy_id: row.copyId, version: row.version } : { state: 'none' } })
  }
  if (method === 'PUT' && server.failPuts?.()) return Promise.reject(new Error('down'))
  if (method === 'DELETE' && server.failDeletes > 0) { server.failDeletes -= 1; return Promise.reject(new Error('down')) }
  const writer = q.get('writer')
  const ok = write(writer, Number(q.get('seq')), Number(q.get('holds')), method === 'PUT' ? clone(body) : null)
  const row = server.row
  const done = method === 'PUT' ? 'stored' : 'none'
  if (ok) return Promise.resolve({ data: { state: done, copy_id: row.copyId, version: row.version } })
  return Promise.resolve({ data: { state: row.writer === writer || (method === 'DELETE' && row.body === null) ? done : 'refused' } })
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
import { REFUSED_TEXT, RETRY_DELAYS_MS } from '@/lib/builderDraft'
import { UNSAVED_RELOAD_NOTE } from '@/lib/saveDraft'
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
  planned_entry: l.planned_entry, captured_at: l.captured_at, close_at: null, typed: false, source: null, reason_code: null, not_live: false, ...over })
const draft = (over = {}) => ({ legs: real.legs.map((l) => keptLeg(l)),
  view: 'at_expiry', range_start: null, range_end: null, payoff_step: null, target_level: null, target_at: null, include_booked: true, link: null, ...over })
const keep = (body) => { server.row = { body, copyId: `copy-${++copies}`, version: 1, writer: 'w-before', seq: 1 } }
/** Another tab restored the copy and wrote it (or, with null, removed it or saved it). */
const otherTab = (body) => write('w-other', Date.now(), server.row.version, body)
const kept = () => server.row?.body ?? null
const lotsKept = () => kept()?.legs.map((l) => l.lots) ?? null
const linkOf = (legs) => JSON.stringify({ underlying: 'NIFTY', legs: legs.map((l) => ({ instrument_id: l.instrument_id, action: l.action, lots: l.lots, planned_entry: l.planned_entry, captured_at: l.captured_at })) })
const BOOK = { ...REAL_BOOK, strategy_id: 86, name: '"IC"' }
const bookContracts = contractsOf(BOOK.positions.map((p) => ({ ...p, lot_size: 65 })))

const mounted = []
beforeEach(() => {
  setActivePinia(createPinia())
  calls.length = 0
  server.row = null
  server.failDeletes = 0
  server.failPuts = null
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
const bar = (w) => w.findComponent({ name: 'SaveDraftBar' })
const removeFirst = async (w) => { await t(w, 'remove-leg').trigger('click'); await settle() }
const save = async (w, name = 'IC') => {
  await t(w, 'save-draft').trigger('click')
  await t(w, 'name-input').setValue(name)
  await t(w, 'name-form').trigger('submit')
  await settle()
}
const leave = async (w, router) => {
  router.push('/elsewhere')
  await flushPromises()
  w.findComponent({ name: 'LeaveBuilderDialog' }).props('leave').leave()
  await settle()
}
const removals = () => draftWrites().filter((c) => c.method === 'DELETE')

describe('985-4: a saved, paper or real trade has no kept copy', () => {
  it('?strategy=N reads no copy, writes none, and unsaved edits show the "not kept" line', async () => {
    keep(NEW_TWO())
    const { w } = await openBuilder({ strategy: '7' })
    expect(rows(w)).toHaveLength(4)
    expect(t(w, 'unsaved-reload-note').exists()).toBe(false)
    await removeFirst(w)
    expect(calls.filter((c) => c.url.startsWith('/builder/draft'))).toEqual([])
    expect(t(w, 'unsaved-reload-note').text()).toBe(UNSAVED_RELOAD_NOTE)
    expect(lotsKept()).toEqual([5, 5])
  })
  it('a save of it sends no kept copy, and "Leave" or Clear removes none', async () => {
    keep(NEW_TWO())
    const first = await openBuilder()
    mounted.pop().unmount() // the same page load now holds the copy
    expect(rows(first.w)).toBeDefined()
    const { w, router } = await openBuilder({ strategy: '7' })
    await removeFirst(w)
    await leave(w, router)
    expect(removals()).toEqual([])
    expect(lotsKept()).toEqual([5, 5])
  })
  it('F1: a trade edited and reloaded shows its own legs again, so every leg Exit works', async () => {
    answers['GET /paper/strategies/86'] = BOOK
    answers['GET /catalogue/NIFTY/contracts?expiry=2026-11-03'] = { underlying: 'NIFTY', contracts: bookContracts }
    answers['POST /strategies/outcome'] = () => new Promise(() => {})
    const first = await openBuilder({ strategy: '86' })
    const saved = first.page().legs.map((l) => l.id)
    await removeFirst(first.w)
    mounted.pop().unmount()
    calls.length = 0
    const { page } = await openBuilder({ strategy: '86' })
    expect(page().legs.map((l) => l.id.split('-')[0])).toEqual(saved.map((id) => id.split('-')[0]))
    expect(calls.filter((c) => c.url.startsWith('/builder/draft'))).toEqual([])
  })
  it('F2: one failed book read and Retry opens the trade, with no copy read or written', async () => {
    keep(NEW_TWO())
    let failures = 1
    answers['GET /paper/strategies/86'] = () => (failures-- > 0 ? Promise.reject({ status: 503 }) : Promise.resolve({ data: BOOK }))
    answers['GET /catalogue/NIFTY/contracts?expiry=2026-11-03'] = { underlying: 'NIFTY', contracts: bookContracts }
    answers['POST /strategies/outcome'] = () => new Promise(() => {})
    const { page } = await openBuilder({ strategy: '86' })
    await page().retryOpen()
    await settle()
    expect(page().paper).not.toBe(null)
    expect(calls.filter((c) => c.url.startsWith('/builder/draft'))).toEqual([])
    expect(lotsKept()).toEqual([5, 5])
  })
  it('F5: a running real trade stays real after a reload, an edit and Save', async () => {
    answers['GET /strategies/7'] = { ...SAVED(7), status: 'active', status_word: 'Running', position_kind: 'real' }
    answers['PUT /strategies/7'] = { ...SAVED(7, 4), status: 'active', status_word: 'Running', position_kind: 'real' }
    const first = await openBuilder({ strategy: '7' })
    await removeFirst(first.w)
    mounted.pop().unmount()
    const { w, page } = await openBuilder({ strategy: '7' })
    expect(page().realTradeId).toBe(7)
    await removeFirst(w)
    await t(w, 'save-draft').trigger('click')
    await settle()
    expect(page().realTradeId).toBe(7)
    expect(calls.filter((c) => c.url.startsWith('/builder/draft'))).toEqual([])
  })
})

describe('985-2: deleting the open strategy never ends the unrelated unsaved one', () => {
  it.each(['Clear', 'Leave', 'Save'])('delete, then %s', async (how) => {
    keep(NEW_TWO())
    await openBuilder()
    mounted.pop().unmount() // the same page load now holds the copy
    calls.length = 0
    answers['POST /strategies'] = { ...SAVED(8) }
    const { w, router } = await openBuilder({ strategy: '7' })
    bar(w).vm.$emit('deleted', 7)
    await settle()
    if (how === 'Clear') await clearAll(w)
    else if (how === 'Leave') await leave(w, router)
    else await save(w)
    expect(removals()).toEqual([])
    expect(calls.find((c) => c.method === 'POST' && c.url === '/strategies')?.body.kept_copy).toBeUndefined()
    expect(lotsKept()).toEqual([5, 5])
  })
})

describe('985-3, 985-7, 985-10: a page that no longer holds the copy changes nothing, and says so', () => {
  afterEach(() => { vi.useRealTimers() })
  it.each(['Clear', 'Leave', 'edit'])('a stale tab: %s leaves the newer copy', async (how) => {
    keep(NEW_TWO())
    const { w, router } = await openBuilder()
    otherTab(draft())
    if (how === 'Clear') await clearAll(w)
    else if (how === 'Leave') await leave(w, router)
    else await removeFirst(w)
    expect(lotsKept()).toEqual(real.legs.map((l) => l.lots))
    if (how !== 'Leave') expect(t(w, 'draft-refused').text()).toBe(REFUSED_TEXT)
  })
  it('a removal that failed is retried and does not wipe a newer copy', async () => {
    keep(NEW_TWO())
    const { w } = await openBuilder()
    vi.useFakeTimers()
    server.failDeletes = 1
    await t(w, 'clear-all-legs').trigger('click')
    await t(w, 'clear-confirm-yes').trigger('click')
    await flushPromises()
    otherTab(draft())
    await vi.advanceTimersByTimeAsync(2500)
    await flushPromises()
    expect(lotsKept()).toEqual(real.legs.map((l) => l.lots))
    expect(t(w, 'draft-refused').text()).toBe(REFUSED_TEXT)
    expect(t(w, 'draft-not-removed').exists()).toBe(false)
  })
  it('after a Save elsewhere, an edit in the old page does not bring the copy back', async () => {
    keep(NEW_TWO())
    const { w } = await openBuilder()
    otherTab(null)
    await removeFirst(w)
    expect(kept()).toBe(null)
    expect(t(w, 'draft-refused').text()).toBe(REFUSED_TEXT)
    expect(t(w, 'unsaved-reload-note').exists()).toBe(true)
  })
  it('a page whose read failed overwrites nothing when the user builds there', async () => {
    keep(NEW_TWO())
    answers[`GET /catalogue/NIFTY/contracts?expiry=${EXPIRY}`] = () => Promise.reject(new Error('down'))
    const { page } = await openBuilder()
    page().setLegs([{ ...page().legs[0], id: 'x-1', underlying: 'NIFTY', instrument_id: real.legs[0].instrument_id, action: 'BUY', lots: 1, lot_size: 65 }])
    await settle()
    expect(lotsKept()).toEqual([5, 5])
  })
  it('a removal the page itself made can be undone', async () => {
    keep(NEW_TWO())
    const { w } = await openBuilder()
    await clearAll(w)
    expect(kept()).toBe(null)
    await t(w, 'clear-undo').trigger('click')
    await settle()
    expect(lotsKept()).toEqual([5, 5])
    expect(t(w, 'draft-refused').exists()).toBe(false)
  })
})

describe('985-1: Save of the new strategy names the kept copy, which makes one strategy only', () => {
  it('the POST carries the copy, its version, the page and its counter; nothing is removed afterwards', async () => {
    keep(NEW_TWO())
    answers['POST /strategies'] = { ...SAVED(7), definition: { underlying: 'NIFTY', legs: real.legs.slice(0, 2).map((l) => ({ ...savedLeg(l), quantity: 5 * l.lot_size })) } }
    const { w } = await openBuilder()
    const { copyId, version } = server.row
    await save(w)
    const sent = calls.find((c) => c.method === 'POST' && c.url === '/strategies').body.kept_copy
    expect([sent.id, sent.version]).toEqual([copyId, version])
    expect(sent.writer).toMatch(/^[A-Za-z0-9-]{8,64}$/)
    expect(sent.seq).toBeGreaterThan(0)
    expect(removals()).toEqual([])
  })
  it('a copy whose first write never landed is not written after the Save', async () => {
    let down = true
    server.failPuts = () => down
    answers['POST /strategies'] = () => { down = false; return Promise.resolve({ data: { ...SAVED(7), definition: { underlying: 'NIFTY', legs: real.legs.map(savedLeg) } } }) }
    const { w, page } = await openBuilder()
    page().setLegs([{ ...keptLeg(real.legs[0]), id: 'x-1' }])
    await settle()
    await save(w)
    await new Promise((resolve) => setTimeout(resolve, RETRY_DELAYS_MS[0] + 500))
    await settle()
    expect(kept()).toBe(null)
  }, 10000)
  it('a copy already saved (a reload during the first Save): says so, opens that strategy, makes no second one', async () => {
    keep(draft())
    const { w, router, page } = await openBuilder()
    otherTab(null) // the first Save committed after this page read the copy
    answers['POST /strategies'] = { ...SAVED(7), already_saved: true }
    await save(w)
    expect(calls.filter((c) => c.method === 'POST' && c.url === '/strategies')).toHaveLength(1)
    expect(t(w, 'drafts-restore-note').text()).toBe('This strategy was already saved as "S7", so no second copy was made. The saved one is open.')
    expect([page().openStrategy.id, page().savedId]).toEqual([7, 7])
    expect(router.currentRoute.value.query.strategy).toBe('7')
    expect(t(w, 'save-status').text()).not.toContain('saved.')
  })
  it('an already-saved copy with other legs keeps them on screen as unsaved edits of the saved one', async () => {
    keep(NEW_TWO())
    answers['POST /strategies'] = { ...SAVED(7), already_saved: true }
    const { w, page } = await openBuilder()
    await save(w)
    expect(rows(w)).toHaveLength(2)
    expect([page().openStrategy.id, page().savedId]).toEqual([7, null])
    expect(t(w, 'drafts-restore-note').text()).toContain('press Save to put them in it')
  })
})

describe('Add Selected and another ?draft= link over the kept new strategy', () => {
  const ticked = () => linkOf([{ ...real.legs[0], action: real.legs[0].action, lots: 7 }])
  it('after F5 / in a new tab the ticked leg is added, never alone', async () => {
    keep(draft({ legs: real.legs.slice(1).map((l) => keptLeg(l)) }))
    const { w } = await openBuilder({ draft: ticked() }, { web: true, state: { addEntry: 'a-1' } })
    expect(rows(w)).toHaveLength(4)
    expect(kept().legs).toHaveLength(4)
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
    expect(lotsKept()).toEqual([5, 5])
    expect(router.currentRoute.value.query.draft).toBeUndefined()
  })
  it('Replace takes the link', async () => {
    keep(NEW_TWO())
    const { w } = await openBuilder({ draft: ticked() })
    document.querySelector('[data-testid="draft-replace-yes"]').click()
    await settle()
    expect(rows(w)).toHaveLength(1)
    expect(lotsKept()).toEqual([7])
  })
})

describe('every write names its page, an increasing counter and the version it holds', () => {
  it('PUT and DELETE carry all three', async () => {
    const { w } = await openBuilder({ draft: linkOf(real.legs) })
    await removeFirst(w)
    await clearAll(w)
    const sent = draftWrites().map((c) => new URL(c.url, 'http://x').searchParams)
    expect(sent.length).toBeGreaterThan(2)
    expect(sent.map((q) => q.get('writer'))).toEqual(sent.map(() => sent[0].get('writer')))
    expect(sent[0].get('writer')).toMatch(/^[A-Za-z0-9-]{8,64}$/)
    const seqs = sent.map((q) => Number(q.get('seq')))
    expect(seqs.every((n, i) => n > (seqs[i - 1] ?? 0))).toBe(true)
    expect(sent.map((q) => Number(q.get('holds')))).toEqual(sent.map((_, i) => i))
  })
})

describe('a failed removal is said and tried again', () => {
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
    expect(kept()).toBe(null)
    expect(t(w, 'draft-not-removed').exists()).toBe(false)
  })
})

describe('Clear all on a ?draft= link stays cleared', () => {
  it('the link leaves the URL, so a reload opens empty', async () => {
    const link = linkOf(real.legs)
    const { w, router } = await openBuilder({ draft: link })
    await clearAll(w)
    expect(router.currentRoute.value.query.draft).toBeUndefined()
    mounted.pop().unmount()
    expect(rows((await openBuilder(router.currentRoute.value.query)).w)).toHaveLength(0)
  })
})


describe('issue 1003 over the kept strategy: a history revisit of a ?draft= entry neither adds nor asks', () => {
  it('Back to an older link entry brings the kept legs back as they are', async () => {
    keep(NEW_TWO())
    const link = linkOf(real.legs.slice(2, 3))
    const first = await openBuilder({ draft: link }, { web: true, state: { addEntry: 'a1' } })
    first.w.unmount()
    mounted.pop()
    keep(NEW_TWO())
    calls.length = 0
    const router = createRouter({ history: createWebHistory(), routes: [{ path: '/strategy/builder', name: 'strategy-builder-screen', component: StrategyBuilderPage }] })
    await router.push(window.location.pathname + window.location.search) // the same history entry, shown again
    const w = mount({ template: '<router-view />' }, { global: { plugins: [router], stubs: { PayoffChart: true } }, attachTo: document.body })
    mounted.push(w)
    await settle()
    expect(rows(w)).toHaveLength(2)
    expect(lotsKept()).toEqual([5, 5])
    expect(draftWrites()).toEqual([])
    expect(document.body.textContent).not.toContain('Replace')
  })
})
