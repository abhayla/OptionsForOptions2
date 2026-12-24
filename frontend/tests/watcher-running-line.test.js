// ADR-340 (PROPOSED; REQ-115 AC-6, REQ-165 AC-6, REQ-049): one plain line, the server's own, only while the server positively
// says the worker's heartbeat is fresh. Every other answer state shows nothing: not read yet, request failed, malformed,
// absent, null, empty, not text, a later poll that fails or says nothing, and an answer too old to trust.
import { describe, it, expect, vi, beforeEach, afterEach } from 'vitest'
import { mount, flushPromises } from '@vue/test-utils'
import { createRouter, createMemoryHistory } from 'vue-router'

const LINE = 'Background watcher running, last reported 10:42:05 IST'
let watch = () => answer({ watcher_line: LINE })
let other = {}
const answer = (extra, state = 'active') => (ids) => Promise.resolve({ data: { ...extra, strategies: ids.split(',').map((id) => ({ strategy_id: Number(id), watch_state: state,
  reason: state === 'active' ? 'active' : 'workers_down', badge_text: 'Monitoring paused', health_text: 'Health unknown', reason_text: 'Why', since_text: null })) } })
const fails = () => Promise.reject({ message: 'no answer', parts: null })

vi.mock('@/services/api', async (importActual) => {
  const actual = await importActual()
  const get = (url, opts) => {
    if (url === '/monitoring-state') return watch(opts.params.ids)
    const a = other[url]
    if (typeof a === 'function') return a()
    return a === undefined ? Promise.reject({ message: 'no answer', parts: null, status: null }) : Promise.resolve({ data: a })
  }
  return { ...actual, default: { get, post: () => Promise.reject({ parts: null }), put: () => Promise.reject({ parts: null }) } }
})

import PositionsPage from '@/pages/PositionsPage.vue'
import LiveStrategiesPage from '@/pages/LiveStrategiesPage.vue'
import { MONITORING_REFRESH_MS, MONITORING_LINE_MAX_AGE_MS } from '@/lib/monitoringState'
import { createPinia, setActivePinia } from 'pinia'
import { resetPlanWatchQueueForTests } from '@/lib/planWatchQueue'
import { resetActiveAlerts } from '@/lib/paperAlerts'
import { legacy } from './_paperList'
import { withPriceTexts } from './_priceTexts'

const row = (id, status_word) => ({ id, name: `"Trade ${id}"`, underlying: 'NIFTY', status_word, updated_at: '2026-11-06T06:00:00Z', first_leg: { expiry: '2026-11-09' } })
const REPLIES = {
  Positions: { '/positions': { read_at: '2026-11-06T11:00:00+05:30', real_pnl: { value: null, pnl_text: null, state: 'failed', reason: null }, pnl_text: null,
    strategies: [{ strategy_id: 11, blocked: false, contracts: [{ tradingsymbol: 'NIFTY26O1923650CE', zerodha_units: 65, units: 65, pending: false, pending_plans: [], pnl: '65.00', pnl_text: '+65.00', pnl_state: 'stated', pnl_reason: null }] }],
    has_outside: false, outside_lots: 0, blocked: false, blocked_strategy_ids: [] } },
  'Live Strategies': { '/strategies': { strategies: [row(5, 'Running')] } },
}
const SCREENS = [['Positions', PositionsPage, '/positions/current-positions'], ['Live Strategies', LiveStrategiesPage, '/strategies/live-strategies']]

const wrappers = []
async function open(component, path) {
  const meta = { title: 'T', parent: 'P', view: 'current' }
  const router = createRouter({ history: createMemoryHistory(), routes: [{ path: '/:p(.*)*', component: { template: '<div/>' }, meta }] })
  router.push(path)
  await router.isReady()
  const w = mount(component, { global: { plugins: [router], stubs: { PayoffChart: true, AdjustCompare: true, LiveStrategyCard: true } } })
  wrappers.push(w)
  await flushPromises()
  return w
}
const lines = (w) => w.findAll('[data-testid="watcher-running-line"]')
const tick = async (ms) => { await vi.advanceTimersByTimeAsync(ms); await flushPromises() }

beforeEach(() => { vi.useFakeTimers(); watch = answer({ watcher_line: LINE }); resetActiveAlerts(); resetPlanWatchQueueForTests()
  setActivePinia(createPinia()); vi.stubGlobal('WebSocket', class { send() {} close() {} }) })
afterEach(() => { wrappers.splice(0).forEach((w) => w.unmount()); vi.unstubAllGlobals(); vi.useRealTimers() })

describe.each(SCREENS)('%s', (name, component, path) => {
  beforeEach(() => { other = REPLIES[name] })

  it('prints the server line once, muted, with no health colour or dot', async () => {
    const w = await open(component, path)
    expect(lines(w)).toHaveLength(1)
    expect(lines(w)[0].text()).toBe(LINE)
    expect(lines(w)[0].classes()).toContain('text-ink-muted')
    expect(lines(w)[0].element.children).toHaveLength(0)
  })

  it.each([
    ['not read yet', () => new Promise(() => {})],
    ['request failed', fails],
    ['not our shape', () => Promise.resolve({ data: { watcher_line: LINE } })],
    ['absent', answer({})],
    ['null (late, unknown, no worker)', answer({ watcher_line: null }, 'paused')],
    ['empty', answer({ watcher_line: '  ' })],
    ['not text', answer({ watcher_line: true })],
  ])('shows nothing: %s', async (_state, reply) => {
    watch = reply
    const w = await open(component, path)
    expect(lines(w)).toHaveLength(0)
  })

  it.each([['fails', fails], ['says nothing', answer({ watcher_line: null }, 'paused')], ['is not our shape', () => Promise.resolve({ data: {} })]])(
    'goes away when a later poll %s', async (_state, reply) => {
      const w = await open(component, path)
      expect(lines(w)).toHaveLength(1)
      watch = reply
      await tick(MONITORING_REFRESH_MS)
      expect(lines(w)).toHaveLength(0)
    })

  it('goes away when later polls never answer', async () => {
    const w = await open(component, path)
    watch = () => new Promise(() => {})
    await tick(MONITORING_LINE_MAX_AGE_MS + 1)
    expect(lines(w)).toHaveLength(0)
  })

  it('an older answer that arrives after a newer failure does not bring it back', async () => {
    let late
    const w = await open(component, path)
    watch = (ids) => new Promise((ok) => { late = () => ok(answer({ watcher_line: LINE })(ids)) })
    await tick(MONITORING_REFRESH_MS)
    watch = fails
    await tick(MONITORING_REFRESH_MS)
    late()
    await flushPromises()
    expect(lines(w)).toHaveLength(0)
  })
})

describe('Positions with real and paper trades: two reads, one line', () => {
  const openRow = withPriceTexts({ strategy_id: 48, name: '"S48"', underlying: 'NIFTY', started_at: '2026-10-28T05:03:10Z', state: 'LIVE', pause_reason: null, as_of: null,
    total: '71.50', booked: '0.00', unbooked: '71.50', legs: [withPriceTexts({ leg_index: 0, instrument_id: 'NSE_FO:1', action: 'SELL', instrument: 'PE', strike: '22300.00',
      expiry: '2026-11-03', quantity: 65, entry_price: '114.25', entry_at: '2026-10-28T05:03:09Z', current_price: '113.60', price_state: 'live',
      price_at: '2026-10-28T11:30:00+05:30', exit_price: null, exited_at: null })] })
  const paper = () => legacy({ 'GET /tracking': { strategies: [openRow], answered_at: '2026-10-28T06:00:00Z' } }, 'GET', '/paper/strategies')
  const noReal = { ...REPLIES.Positions['/positions'], strategies: [] }
  const say = (bad) => (ids) => (ids === bad ? fails() : answer({ watcher_line: LINE })(ids))

  it.each([
    ['both say it', REPLIES.Positions['/positions'], null, 1],
    ['only paper trades run', noReal, null, 1],
    ['the paper read fails', REPLIES.Positions['/positions'], '48', 0],
    ['the real read fails', REPLIES.Positions['/positions'], '11', 0],
  ])('%s', async (_state, positions, bad, count) => {
    other = new Proxy({ '/positions': positions }, { get: (t, url) => (url === '/paper/strategies' ? paper() : t[url]) })
    watch = say(bad)
    const w = await open(PositionsPage, '/positions/current-positions')
    expect(lines(w)).toHaveLength(count)
  })
})
