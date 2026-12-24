// ADR-330 (70) second tab, walk of PR 1008 (24 Dec, c7): another tab records a different change on the same trade while this tab holds an
// unrecorded one. The book wins (ADR-016), and this tab SAYS that its change was not kept, in the sentence the screen already has for that.
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import { createMemoryHistory, createRouter } from 'vue-router'
import StrategyBuilderPage from '@/pages/StrategyBuilderPage.vue'
import { UNKNOWN_EXIT_WINDOW_MS } from '@/lib/sharedStateText'
import REAL from './fixtures/paper-book-63.json'
import { legacy } from './_paperList'

const calls = []
let answers = {}
vi.mock('@/services/api', async (importActual) => {
  const actual = await importActual()
  const respond = (method, url, body) => {
    calls.push({ method, url, body })
    const a = answers[`${method} ${url}`] ?? legacy(answers, method, url)
    if (a === undefined || a === null) return Promise.reject(new Error(`unmocked ${method} ${url}`))
    return typeof a === 'function' ? a(body) : Promise.resolve({ data: a })
  }
  return { ...actual, default: { get: (u) => respond('GET', u), post: (u, b) => respond('POST', u, b), put: (u, b) => respond('PUT', u, b), patch: (u, b) => respond('PATCH', u, b) } }
})

const t = (w, id) => w.find(`[data-testid="${id}"]`)
const CONTRACTS = REAL.positions.map((p) => ({ contract_id: p.contract_id, exchange_segment: 'NSE_FO', exchange_token: p.contract_id,
  instrument_type: p.instrument, expiry: p.expiry, strike: p.strike, lot_size: 65, symbol: `NIFTY${p.strike}${p.instrument}` }))
const BOOK = { ...REAL, strategy_id: 86, name: '"IC"' }
const OPEN = BOOK.positions.filter((p) => p.net_quantity !== 0)
const OPEN_IDS = OPEN.map((p) => p.contract_id)
const afterExitOf = (id) => ({ ...BOOK, positions: BOOK.positions.map((p) => (p.contract_id === id ? { ...p, net_quantity: 0 } : p)) })
const orderPosts = () => calls.filter((c) => c.method === 'POST' && c.url === '/paper/strategies/86/orders')
const S = (w) => w.vm.$.setupState
const mounted = []

beforeEach(() => { vi.useFakeTimers(); globalThis.localStorage?.clear() }) // Lane FJ: the lock is kept in the browser (localStorage), not the tab
afterEach(() => { vi.useRealTimers(); while (mounted.length) mounted.pop().unmount(); document.body.innerHTML = '' })

async function remount() {
  const r = createRouter({ history: createMemoryHistory(), routes: [{ path: '/strategy/builder', component: StrategyBuilderPage }] })
  await r.push('/strategy/builder?strategy=86')
  await r.isReady()
  const w = mount(StrategyBuilderPage, { global: { plugins: [r], stubs: { PayoffChart: true } }, attachTo: document.body })
  mounted.push(w)
  await flushPromises()
  return w
}


import { dropExitLock, exitLockFor, saveExitLock } from '@/lib/unknownLocks'

const note = (w) => (t(w, 'staged-not-kept').exists() ? t(w, 'staged-not-kept').text() : null)
const addLot = async (w, id) => { // this tab's own unrecorded change on one leg
  S(w).setLegs(S(w).legs.map((l) => (l.contract_id === id ? { ...l, lots: l.lots + 1 } : { ...l })), true)
  await flushPromises()
}
async function tab() {
  calls.length = 0
  answers = {
    'GET /strategies': { strategies: [] },
    'GET /paper/strategies/86': BOOK,
    'GET /catalogue/NIFTY/contracts?expiry=2026-11-03': { underlying: 'NIFTY', contracts: CONTRACTS },
    'POST /strategies/outcome': () => new Promise(() => {}),
    'POST /strategies/leg-edit': () => new Promise(() => {}),
  }
  return remount()
}
/** The other tab posts (its lock is in the browser), is answered, and drops the lock; this tab hears both. */
async function otherTabRecords(book) {
  const tell = async () => { window.dispatchEvent(new StorageEvent('storage', { key: 'ofo.exitUnknown' })); await flushPromises() }
  saveExitLock(86, { at: Date.now(), out: true, before: null, units: null, expected: null, names: 'the other leg', key: 'k-other', sig: '[]', waiting: null, move: false, seen: Date.now() })
  await tell()
  answers['GET /paper/strategies/86'] = book
  dropExitLock(86, exitLockFor(86))
  await tell()
  await vi.advanceTimersByTimeAsync(2000)
  await flushPromises()
}
const MOVED = /^The change waiting on .+ was not kept because the trade changed; stage it again\.$/
const NOT_MOVED = /^The change waiting on .+ was not kept; stage it again\.$/

describe('a change not yet recorded here, dropped because another tab recorded one', () => {
  it('the other tab is still posting (the book has not moved): says so, and does not put the change back or send it', async () => {
    const w = await tab()
    await addLot(w, OPEN_IDS[1])
    const staged = S(w).legs.find((l) => l.contract_id === OPEN_IDS[1]).lots
    await otherTabRecords(afterExitOf(OPEN_IDS[0]))
    expect(note(w)).toMatch(NOT_MOVED)
    expect(S(w).legs.find((l) => l.contract_id === OPEN_IDS[1]).lots).toBe(staged - 1)
    expect(S(w).pendingOrders).toEqual([])
    expect(orderPosts()).toHaveLength(0)
  })
  it('the same when this tab only learns it from its own read of the book (the Orderbook link)', async () => {
    const w = await tab()
    await addLot(w, OPEN_IDS[1])
    answers['GET /paper/strategies/86'] = afterExitOf(OPEN_IDS[0])
    await S(w).openPaperOrderbook()
    await flushPromises()
    expect(note(w)).toMatch(MOVED)
  })
  it('says nothing when this tab had no unrecorded change', async () => {
    const w = await tab()
    await otherTabRecords(afterExitOf(OPEN_IDS[0]))
    expect(note(w)).toBeNull()
  })
  const removeLeg = async (w) => { S(w).setLegs(S(w).legs.filter((l) => l.contract_id !== OPEN_IDS[0]), true); await flushPromises() }
  it('says nothing when the book already holds the very change this tab held', async () => {
    const w = await tab()
    await removeLeg(w)
    answers['GET /paper/strategies/86'] = afterExitOf(OPEN_IDS[0])
    await S(w).openPaperOrderbook()
    await flushPromises()
    expect(note(w)).toBeNull()
  })
  it('the sentence goes when the book then records the very change that was dropped (never "stage it again" for it)', async () => {
    const w = await tab()
    await removeLeg(w)
    await otherTabRecords(afterExitOf(OPEN_IDS[0]))
    await S(w).openPaperOrderbook()
    await flushPromises()
    expect(note(w)).toBeNull()
  })
  it('says nothing for the orders this tab posted itself', async () => {
    const w = await tab()
    answers['POST /paper/strategies/86/orders'] = () => { answers['GET /paper/strategies/86'] = afterExitOf(OPEN_IDS[0]); return Promise.resolve({ data: { orders: [{ id: 9 }] } }) }
    S(w).exitPaper(OPEN_IDS[0], 1)
    await flushPromises()
    await t(w, 'paper-confirm-button').trigger('click')
    await flushPromises()
    await vi.advanceTimersByTimeAsync(2000)
    await flushPromises()
    expect(orderPosts()).toHaveLength(1)
    expect(S(w).paper.net.map((l) => l.contract_id)).not.toContain(OPEN_IDS[0])
    expect(note(w)).toBeNull()
  })
})
