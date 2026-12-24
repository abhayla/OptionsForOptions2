// ADR-019 Q201 / ADR-017: while an exit's outcome is unknown the builder still shows the legs and figures from before it, so the page says so,
// beside the existing "not known yet" line, with the dialog open or closed, until a good read decides. The REAL builder page.
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import { createMemoryHistory, createRouter } from 'vue-router'
import StrategyBuilderPage from '@/pages/StrategyBuilderPage.vue'
import { UNKNOWN_EXIT_WINDOW_MS } from '@/lib/sharedStateText'
import { EXIT_CHECKING_TEXT, EXIT_UNCONFIRMED_VIEW_TEXT } from '@/lib/usePaperExit'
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

beforeEach(() => { vi.useFakeTimers(); globalThis.localStorage?.clear() })
afterEach(() => { vi.useRealTimers(); while (mounted.length) mounted.pop().unmount(); document.body.innerHTML = '' })

async function unknownExit() {
  calls.length = 0
  answers = {
    'GET /strategies': { strategies: [] },
    'POST /paper/strategies/86/orders': () => Promise.reject({ status: 503, message: 'x', parts: null }), // no answer: unknown
    'GET /paper/strategies/86': BOOK, // the book is read, unchanged (the server has not committed YET)
    'GET /catalogue/NIFTY/contracts?expiry=2026-11-03': { underlying: 'NIFTY', contracts: CONTRACTS },
    'POST /strategies/outcome': () => new Promise(() => {}),
    'POST /strategies/leg-edit': () => new Promise(() => {}),
  }
  const r = createRouter({ history: createMemoryHistory(), routes: [{ path: '/strategy/builder', component: StrategyBuilderPage }] })
  await r.push('/strategy/builder?strategy=86')
  await r.isReady()
  const w = mount(StrategyBuilderPage, { global: { plugins: [r], stubs: { PayoffChart: true } }, attachTo: document.body })
  mounted.push(w)
  await flushPromises()
  S(w).exitPaper(OPEN_IDS[0], 1) // a PARTIAL exit: 1 lot of the leg
  await flushPromises()
  await t(w, 'paper-confirm-button').trigger('click')
  await flushPromises()
  return w
}

const LINE = 'The exit is not confirmed. The legs and figures shown here are from before it and may be out of date.'

describe('an unknown exit: the page says the legs and figures are from before it', () => {
  it('shows beside the existing line, stays after the dialog is closed and across a read that decides nothing, goes when a good read shows the exit', async () => {
    expect(EXIT_UNCONFIRMED_VIEW_TEXT).toBe(LINE)
    const w = await unknownExit()
    expect(t(w, 'book-exit-unconfirmed').text()).toBe(LINE)
    await t(w, 'paper-cancel').trigger('click')
    await flushPromises()
    expect(t(w, 'paper-confirm-button').exists()).toBe(false)
    expect(t(w, 'paper-book').text()).toContain(EXIT_CHECKING_TEXT)
    expect(t(w, 'book-exit-unconfirmed').text()).toBe(LINE)
    answers['GET /paper/strategies/86'] = () => Promise.reject({ status: 503, message: 'x', parts: null })
    await vi.advanceTimersByTimeAsync(6000)
    await flushPromises()
    expect(t(w, 'book-exit-unconfirmed').exists()).toBe(true)
    answers['GET /paper/strategies/86'] = afterExitOf(OPEN_IDS[0])
    await vi.advanceTimersByTimeAsync(6000)
    await flushPromises()
    expect(t(w, 'book-exit-unconfirmed').exists()).toBe(false)
  })
  it('no line before any exit', async () => {
    answers = { 'GET /strategies': { strategies: [] }, 'GET /paper/strategies/86': BOOK, 'GET /catalogue/NIFTY/contracts?expiry=2026-11-03': { underlying: 'NIFTY', contracts: CONTRACTS }, 'POST /strategies/outcome': () => new Promise(() => {}) }
    globalThis.localStorage?.clear()
    const r = createRouter({ history: createMemoryHistory(), routes: [{ path: '/strategy/builder', component: StrategyBuilderPage }] })
    await r.push('/strategy/builder?strategy=86')
    await r.isReady()
    const w = mount(StrategyBuilderPage, { global: { plugins: [r], stubs: { PayoffChart: true } }, attachTo: document.body })
    mounted.push(w)
    await flushPromises()
    expect(t(w, 'paper-book').exists()).toBe(true)
    expect(t(w, 'book-exit-unconfirmed').exists()).toBe(false)
  })
})
