// GC-TP step 3c (REQ-109 AC-9; Sensibull Add to Drafts 166-173 -> Drafts Mode 274-279): after Add to Paper confirms, the REAL page
// re-reads the paper book and enters Drafts Mode, so a second press can never record the same opening orders twice.
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import { createMemoryHistory, createRouter } from 'vue-router'
import StrategyBuilderPage from '@/pages/StrategyBuilderPage.vue'
import { PAPER_BOOK_UNREADABLE, PAPER_MODE_LABEL, netLegsFromBook } from '@/lib/paperDrafts'
import { PAPER_ADDED_TEXT } from '@/lib/tracking'
import { PAPER_REREAD_FAILED_TEXT } from '@/lib/sharedStateText'
import { resetExitLocks } from '@/lib/unknownLocks'
import REAL from './fixtures/paper-book-63.json'
import { confirmPaperName } from './helpers/paperName'

const calls = []
let answers = {}
vi.mock('@/services/api', async (importActual) => {
  const actual = await importActual()
  const respond = (method, url, body) => {
    calls.push({ method, url, body })
    const a = answers[`${method} ${url}`]
    if (a === undefined && method === 'GET' && url === '/market/exit-state') return Promise.resolve({ data: { closed: false, sentence: null, next_open_at: null } }) // ADR-330 (60) on Add to Paper (FA2 item A)
    if (a === undefined) return Promise.reject(new Error(`unmocked ${method} ${url}`))
    return typeof a === 'function' ? a(body) : Promise.resolve({ data: a })
  }
  return { ...actual, default: { get: (u) => respond('GET', u), post: (u, b) => respond('POST', u, b), put: (u, b) => respond('PUT', u, b) } }
})

const t = (w, id) => w.find(`[data-testid="${id}"]`)
const CONTRACTS = REAL.positions.map((p) => ({ contract_id: p.contract_id, exchange_segment: 'NSE_FO', exchange_token: p.contract_id,
  instrument_type: p.instrument, expiry: p.expiry, strike: p.strike, lot_size: 65, symbol: `NIFTY${p.strike}${p.instrument}` }))
// an unsaved plan of the book's 4 open contracts, entries at the book's averages
const PLAN = () => netLegsFromBook(REAL, CONTRACTS).map((l, i) => ({ ...l, id: `leg-${i}`, typed: false, captured_at: REAL.answered_at }))
const BOOK_70 = { ...REAL, strategy_id: 70, name: '"Iron"' }

beforeEach(() => {
  resetExitLocks() // Lane FB2: the add-unknown lock is kept per browser (lib/unknownLocks.js): each test starts without one
  globalThis.sessionStorage?.clear()
  calls.length = 0
  answers = {
    'GET /strategies': { strategies: [] },
    'POST /strategies': { id: 70, revision: 1, name: '"Iron"' },
    'POST /paper/strategies/70/orders': BOOK_70,
    'GET /paper/strategies/70': BOOK_70,
    'GET /catalogue/NIFTY/contracts?expiry=2026-11-03': { underlying: 'NIFTY', contracts: CONTRACTS },
    'POST /strategies/outcome': () => new Promise(() => {}),
    'POST /strategies/leg-edit': () => new Promise(() => {}),
  }
})
afterEach(() => vi.useRealTimers())


const mountPage = async () => {
  const router = createRouter({ history: createMemoryHistory(), routes: [{ path: '/strategy/builder', component: StrategyBuilderPage }, { path: '/positions/current-positions', component: { template: '<p />' } }] })
  await router.push('/strategy/builder')
  await router.isReady()
  const w = mount(StrategyBuilderPage, { global: { plugins: [router], stubs: { PayoffChart: true } } })
  await flushPromises()
  w.vm.$.setupState.setLegs(PLAN())
  await flushPromises()
  return w
}
// ADR-330 (28): this page's outcome never answers, so its prices are not live and the confirm list asks for the tick first
const confirmList = async (w) => {
  await t(w, 'paper-not-live-ack').setValue(true)
  await t(w, 'paper-confirm-button').trigger('click')
}
const posts = () => calls.filter((c) => c.method === 'POST' && c.url === '/paper/strategies/70/orders')

describe('Add to Paper ends in Drafts Mode', () => {
  it('action row: Confirm -> Drafts Mode, Add to Paper gone, ONE POST, toast still shown', async () => {
    const w = await mountPage()
    await t(w, 'add-to-paper').trigger('click')
    await flushPromises()
    await confirmPaperName(w)
    await confirmList(w)
    await flushPromises()
    expect(t(w, 'paper-mode-label').text()).toBe(PAPER_MODE_LABEL)
    expect(t(w, 'add-to-paper').exists()).toBe(false)
    expect(t(w, 'save-draft').exists()).toBe(false)
    expect(t(w, 'legs-frame').attributes('data-paper-mode')).toBe('true')
    expect(posts()).toHaveLength(1)
    expect(t(w, 'paper-toast-message').text()).toBe(PAPER_ADDED_TEXT)
  })

  it('"..." menu: same end state, no second Add to Paper', async () => {
    const w = await mountPage()
    await t(w, 'more-menu').trigger('click')
    await t(w, 'menu-add-to-paper').trigger('click')
    await flushPromises()
    await confirmPaperName(w)
    await confirmList(w)
    await flushPromises()
    expect(t(w, 'paper-mode-label').exists()).toBe(true)
    expect(t(w, 'menu-add-to-paper').exists()).toBe(false)
    expect(posts()).toHaveLength(1)
  })

  it('POST refused with text: stays a plan, Add to Paper available, refusal shown', async () => {
    answers['POST /paper/strategies/70/orders'] = () => Promise.reject({ status: 422, parts: { what_happened: 'Refused for a test reason.' } }) // a 4xx: nothing stored
    const w = await mountPage()
    await t(w, 'add-to-paper').trigger('click')
    await flushPromises()
    await confirmPaperName(w)
    await confirmList(w)
    await flushPromises()
    expect(t(w, 'paper-mode-label').exists()).toBe(false)
    expect(w.text()).toContain('Refused for a test reason.')
    expect(t(w, 'add-to-paper').exists()).toBe(true)
    expect(t(w, 'add-to-paper').attributes('disabled')).toBeUndefined()
  })

  it('POST network failure: stays a plan, Add to Paper available', async () => {
    answers['POST /paper/strategies/70/orders'] = () => Promise.reject(new Error('network'))
    const w = await mountPage()
    await t(w, 'add-to-paper').trigger('click')
    await flushPromises()
    await confirmPaperName(w)
    await confirmList(w)
    await flushPromises()
    expect(t(w, 'paper-mode-label').exists()).toBe(false)
    // Lane FB2 (ADR-017): a post with no answer may be stored; Add to Paper stays locked until the book has been read
    expect(t(w, 'add-to-paper').attributes('disabled')).toBeDefined()
    expect(t(w, 'add-unknown-note').exists()).toBe(true)
  })

  it('re-read fails: the failure is shown and Add to Paper stays disabled (no silent plan with a live button)', async () => {
    const w = await mountPage()
    await t(w, 'add-to-paper').trigger('click')
    await flushPromises()
    await confirmPaperName(w)
    answers['GET /paper/strategies/70'] = () => Promise.reject(new Error('network'))
    await confirmList(w)
    await flushPromises()
    expect(posts()).toHaveLength(1)
    expect(t(w, 'paper-mode-label').exists()).toBe(false)
    // R2 F1: the order was stored; no line on screen (while the re-read retries) may say nothing was changed or no order was placed
    expect(t(w, 'open-error').exists() ? t(w, 'open-error').text() : '').not.toContain('no order was placed')
    expect(w.text()).not.toContain(PAPER_BOOK_UNREADABLE)
    expect(t(w, 'add-to-paper').attributes('disabled')).toBeDefined()
  })

  it('re-read fails to the end: the shared placed-but-not-loaded line, never the false one', async () => {
    vi.useFakeTimers()
    const w = await mountPage()
    await t(w, 'add-to-paper').trigger('click')
    await flushPromises()
    await confirmPaperName(w)
    answers['GET /paper/strategies/70'] = () => Promise.reject(new Error('network'))
    await confirmList(w)
    await vi.advanceTimersByTimeAsync(5000)
    await flushPromises()
    expect(w.text()).toContain(PAPER_REREAD_FAILED_TEXT)
    expect(t(w, 'open-error').exists() ? t(w, 'open-error').text() : '').not.toContain('no order was placed')
  })

  it('re-read answers a book not in the catalogue (unmatched): never the false line', async () => {
    const w = await mountPage()
    await t(w, 'add-to-paper').trigger('click')
    await flushPromises()
    await confirmPaperName(w)
    answers['GET /catalogue/NIFTY/contracts?expiry=2026-11-03'] = { underlying: 'NIFTY', contracts: [] }
    await confirmList(w)
    await flushPromises()
    expect(t(w, 'open-error').exists() ? t(w, 'open-error').text() : '').not.toContain('no order was placed')
  })
})
