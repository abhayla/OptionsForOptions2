// Spec basis: ADR-330 point (73): a held position is real: no paper-only box, and no sentence saying there are no real positions.
import { describe, it, expect, vi, beforeEach, afterEach } from 'vitest'
import { mount, flushPromises } from '@vue/test-utils'
import { createRouter, createMemoryHistory } from 'vue-router'
import REAL0 from './fixtures/paper-strategies.json'
import { closedFrom } from './_closedRows'

const REAL = { ...REAL0, strategies: REAL0.strategies.map((s) => ({ ...s, closed: closedFrom(s.positions) })) }
const calls = []
let answers = {}
vi.mock('@/services/api', async (importActual) => {
  const actual = await importActual()
  const reply = (method) => (url, body) => {
    calls.push([method, url, body])
    const a = answers[`${method} ${url}`]
    return a ? a() : Promise.reject({ message: 'no answer', parts: null, status: null })
  }
  return { ...actual, default: { get: reply('GET'), post: reply('POST') } }
})

import PositionsPage from '@/pages/PositionsPage.vue'
import PaperStrategies from '@/components/strategy/PaperStrategies.vue'

const ok = (data) => () => Promise.resolve({ data })
const t = (w, id) => w.get(`[data-testid="${id}"]`)
const all = (w, id) => w.findAll(`[data-testid="${id}"]`)
const has = (w, id) => w.find(`[data-testid="${id}"]`).exists()
const own = (symbol, units, zerodha, over = {}) => ({ tradingsymbol: symbol, zerodha_units: zerodha, units, pending: false, pending_plans: [], pnl: '65.00', pnl_text: '+65.00', pnl_state: 'stated', pnl_reason: null, ...over })
// the server's real_pnl object (Lane S, ADR-330 (24)); every string below is what the server would send, the browser only prints it
const REAL_PNL = { value: '65.00', pnl_text: '+65.00', state: 'stated', reason: null, source: 'Zerodha', read_at: '2026-10-29T10:00:00+05:30', caption: 'Zerodha, as at 10:00:00 IST', excludes_note: null }
const pos = (strategies, over = {}) => ({ read_at: '2026-10-29T10:00:00+05:30', real_pnl: REAL_PNL, pnl_text: REAL_PNL.pnl_text, strategies, has_outside: false, outside_lots: 0, blocked: false, blocked_strategy_ids: [], ...over })
const withReal = (real, strategies) => pos(strategies, { real_pnl: { ...REAL_PNL, ...real }, pnl_text: real.pnl_text ?? null })
const REAL_ONE = pos([{ strategy_id: 1, blocked: false, contracts: [own('NIFTY26O1923650CE', 65, 65)] }])
const refused = () => Promise.reject({ status: 409, parts: { what_happened: 'Connect your Zerodha account to continue.', impact: 'i', what_is_blocked: 'b', next_action: 'n' } })

async function page(url = '/p') {
  const router = createRouter({
    history: createMemoryHistory(),
    routes: [
      { path: '/p', component: PositionsPage, meta: { title: 'T', parent: 'Positions', view: 'current' } },
      { path: '/positions/current-positions', component: { template: '<div/>' } },
      { path: '/strategy/builder', component: { template: '<div/>' } },
      { path: '/strategy/:id/execute', component: { template: '<div/>' } },
    ],
  })
  router.push(url)
  await router.isReady()
  const w = mount(PositionsPage, { attachTo: document.body, global: { plugins: [router] } }) // attached: isVisible reads the v-show style
  await flushPromises()
  return { w, router }
}

beforeEach(() => { calls.length = 0; answers = {}; vi.useFakeTimers() })
afterEach(() => vi.useRealTimers())

const EMPTY_REASON = 'No real positions are open in your strategies.'
const books = (kind) => ({ ...REAL, strategies: REAL.strategies.map((s, i) => ({ ...s, position_kind: i === 0 ? kind : 'paper' })) })
const load = async (kind, positions) => {
  answers['GET /positions'] = positions
  answers['GET /paper/strategies'] = ok(books(kind))
  answers['GET /features'] = ok({ order_path: 'on' })
  return (await page()).w
}
const emptyReal = ok(withReal({ state: 'empty', pnl_text: null, value: null, reason: EMPTY_REASON }, []))

describe('Positions with a position held at the broker (ADR-330 (73))', () => {
  it('all paper: the Paper mode box and the no-real-positions reason are as before', async () => {
    const w = await load('paper', emptyReal)
    expect(t(w, 'paper-mode-header').text()).toBe('Paper mode')
    expect(t(w, 'totals-real-reason').text()).toBe(EMPTY_REASON)
  })
  for (const kind of ['real', 'unknown']) {
    it(`a ${kind} row: no Paper mode box, no "no real positions" sentence`, async () => {
      const w = await load(kind, emptyReal)
      expect(has(w, 'paper-mode-header')).toBe(false)
      expect(w.text()).not.toContain(EMPTY_REASON)
      expect(t(w, 'totals-real').text()).toBe('—')
    })
  }
  it('broker off with no server reason: the fallback sentence is not shown beside a held position', async () => {
    const off = ok({ ...withReal({ state: 'not_connected', pnl_text: null, value: null, reason: null }, []), broker_connected: false })
    const w = await load('real', off)
    expect(w.text()).not.toContain('no real positions are shown')
  })
})
