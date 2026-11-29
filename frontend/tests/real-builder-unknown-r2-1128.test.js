// Spec basis: ADR-330 point (73); coordinator 29 Nov. The builder, a book whose kind is REAL: a lost reply on an exit is never decided by legs
// (they never move) and never prints "Exit placed on paper": no lock, Confirm again re-sends the SAME client_request_id. A paper book keeps its lock.
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import { createMemoryHistory, createRouter } from 'vue-router'
import StrategyBuilderPage from '@/pages/StrategyBuilderPage.vue'
import { resetExitLocks } from '@/lib/unknownLocks'
import REAL from './fixtures/paper-book-63.json'
import { legacy } from './_paperList'
import { paperDialogTitle } from '@/lib/paperDrafts'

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
const OPEN_IDS = REAL.positions.filter((p) => p.net_quantity !== 0).map((p) => p.contract_id)
const orderPosts = () => calls.filter((c) => c.method === 'POST' && c.url === '/paper/strategies/86/orders')
const S = (w) => w.vm.$.setupState
const mounted = []
beforeEach(() => { vi.useFakeTimers(); globalThis.localStorage?.clear(); resetExitLocks(); calls.length = 0 })
afterEach(() => { vi.useRealTimers(); while (mounted.length) mounted.pop().unmount(); document.body.innerHTML = '' })

async function lostReply(kind) {
  const book = { ...REAL, strategy_id: 86, name: '"IC"', position_kind: kind }
  answers = {
    'GET /strategies': { strategies: [] },
    'POST /paper/strategies/86/orders': () => Promise.reject({ status: 503, message: 'x', parts: null }),
    'GET /paper/strategies/86': book,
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
  S(w).exitPaper(OPEN_IDS[0], 1)
  await flushPromises()
  await t(w, 'paper-confirm-button').trigger('click')
  await flushPromises()
  return w
}

describe('builder, lost reply on an exit', () => {
  it('real book: no lock, no paper wording, the second Confirm re-sends the SAME key', async () => {
    const w = await lostReply('real')
    expect(orderPosts()).toHaveLength(1)
    expect(S(w).exitBlocked).toBe(false)
    expect(document.body.textContent).not.toContain('Exit placed on paper')
    await vi.advanceTimersByTimeAsync(6000) // the dialog's own 5 s hold after an unknown reply; the re-send is the same key, so it is safe
    await flushPromises()
    const btn = t(w, 'paper-confirm-button')
    expect(btn.exists() && !btn.element.disabled).toBe(true)
    await btn.trigger('click')
    await flushPromises()
    expect(orderPosts()).toHaveLength(2)
    expect(orderPosts()[1].body.client_request_id).toBe(orderPosts()[0].body.client_request_id)
  })
  it('paper book: the lock holds as before (Confirm sends nothing second)', async () => {
    const w = await lostReply('paper')
    expect(S(w).exitBlocked).toBe(true)
    expect(orderPosts()).toHaveLength(1)
  })
})

describe('add-only title by kind', () => {
  it('real: "Add to Real (stored, not sent)"; paper unchanged', () => {
    const add = [{ kind: 'add' }]
    expect(paperDialogTitle(add, 'real')).toBe('Add to Real (stored, not sent)')
    expect(paperDialogTitle(add)).toBe('Add to Paper')
    expect(paperDialogTitle(add, 'paper')).toBe('Add to Paper')
  })
})
