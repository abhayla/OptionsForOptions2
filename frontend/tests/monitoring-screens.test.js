// Issue 627 (REQ-115 AC-6, ADR-330 (84)): with the worker down, EVERY screen that shows a running trade, its open alerts or
// its trigger states says so, with the server's own words (GET /monitoring-state, MonitoringBadge). Real case, 24 Dec walk
// with the worker killed: Home, My Strategies, Alerts, Opportunities and real Positions showed the trade as if watched,
// and the Plan watch box kept the state word "Watching" under the "Monitoring paused" badge.
import { describe, it, expect, vi, beforeEach, afterEach } from 'vitest'
import { mount, flushPromises } from '@vue/test-utils'
import { createRouter, createMemoryHistory } from 'vue-router'

let answers = {}
const asked = []
let watch = 'paused'
vi.mock('@/services/api', async (importActual) => {
  const actual = await importActual()
  const get = (url, opts) => {
    if (url === '/monitoring-state') {
      asked.push(opts.params.ids)
      const strategies = opts.params.ids.split(',').map((id) => ({ strategy_id: Number(id), watch_state: watch, reason: watch === 'active' ? 'active' : 'workers_down',
        badge_text: 'Monitoring paused', health_text: 'Health unknown', reason_text: 'Not being watched: no worker has reported in the last 2 minutes.', since_text: null }))
      return Promise.resolve({ data: { strategies } })
    }
    const a = answers[url]
    return a === undefined ? Promise.reject({ message: 'no answer', parts: null, status: null }) : Promise.resolve({ data: a })
  }
  return { ...actual, default: { get, post: () => Promise.reject({ parts: null }), put: () => Promise.reject({ parts: null }) } }
})

import HomeOverviewPage from '@/pages/HomeOverviewPage.vue'
import MyStrategiesPage from '@/pages/MyStrategiesPage.vue'
import AlertsPage from '@/pages/AlertsPage.vue'
import AdjustmentOpportunitiesPage from '@/pages/AdjustmentOpportunitiesPage.vue'
import PositionsPage from '@/pages/PositionsPage.vue'
import AdjustmentsPage from '@/pages/AdjustmentsPage.vue'
import PlanWatch from '@/components/strategy/PlanWatch.vue'
import { resetPlanWatchQueueForTests } from '@/lib/planWatchQueue'
import { resetActiveAlerts } from '@/lib/paperAlerts'

const wrappers = []
async function open(component, path = '/p', meta = { title: 'T', parent: 'P' }) {
  const router = createRouter({ history: createMemoryHistory(), routes: [{ path: '/:p(.*)*', component: { template: '<div/>' }, meta }] })
  router.push(path)
  await router.isReady()
  const w = mount(component, { global: { plugins: [router] } })
  wrappers.push(w)
  await flushPromises()
  return w
}
const badges = (w) => w.findAll('[data-testid="monitoring-badge"]')
const row = (id, status_word) => ({ id, name: `"Trade ${id}"`, underlying: 'NIFTY', status_word, updated_at: '2026-11-06T06:00:00Z', first_leg: { expiry: '2026-11-09' } })
const STRATEGIES = { strategies: [row(5, 'Running'), row(6, 'Draft')] }
const alert = (id, strategy_id) => ({ id, strategy_id, strategy_name: '"Trade"', kind: 'plan_loss_stop', text: 'Loss stop reached', fired_line: 'Fired at 11:02',
  position_kind: 'paper', position_kind_text: null, answers: [] })
const group = (strategy_id, has_open) => ({ group: `g${strategy_id}`, strategy_id, strategy_name: '"Trade"', shown_at: '2026-11-06T06:00:00Z', label: 'Your rule', has_open,
  records: [{ id: strategy_id, condition: 'c', can_act: has_open, outcome: has_open ? 'open' : 'lapsed', outcome_text: 'Open' }] })

const SCREENS = [
  ['Home recent strategies', HomeOverviewPage, '/home/overview', { '/strategies': STRATEGIES }, '5'],
  ['My Strategies', MyStrategiesPage, '/strategies/my-strategies', { '/strategies': STRATEGIES }, '5'],
  ['Alerts Active', AlertsPage, '/alerts/active', { '/alerts/active': { count: 2, alerts: [alert(1, 7), alert(2, 7)] } }, '7'],
  ['Adjustment opportunities', AdjustmentOpportunitiesPage, '/positions/adjustment-opportunities',
    { '/adjustment-opportunities': { counts: [], dismiss_reasons: [], groups: [group(8, true), group(9, false)] } }, '8'],
  ['Positions, real trades', PositionsPage, '/positions/current-positions', {
    '/positions': { read_at: '2026-11-06T11:00:00+05:30', real_pnl: { value: null, pnl_text: null, state: 'failed', reason: null }, pnl_text: null,
      strategies: [{ strategy_id: 11, blocked: false, contracts: [{ tradingsymbol: 'NIFTY26O1923650CE', zerodha_units: 65, units: 65, pending: false, pending_plans: [], pnl: '65.00', pnl_text: '+65.00', pnl_state: 'stated', pnl_reason: null }] }],
      has_outside: false, outside_lots: 0, blocked: false, blocked_strategy_ids: [] },
  }, '11'],
  ['Adjustments, one trade’s rules', AdjustmentsPage, '/strategies/adjustments?trade=12', {}, '12'],
]

beforeEach(() => { answers = {}; asked.length = 0; watch = 'paused'; resetActiveAlerts(); resetPlanWatchQueueForTests() })
afterEach(() => wrappers.splice(0).forEach((w) => w.unmount()))

describe.each(SCREENS)('%s', (_name, component, path, replies, ids) => {
  const meta = component === PositionsPage ? { title: 'T', parent: 'Positions', view: 'current' } : { title: 'T', parent: 'P' }
  it('says "Monitoring paused" for the running trade when the worker is down', async () => {
    answers = replies
    const w = await open(component, path, meta)
    expect(asked).toContain(ids) // only running trades are asked about
    expect(badges(w)).toHaveLength(1)
    expect(badges(w)[0].text()).toContain('Monitoring paused')
    expect(badges(w)[0].text()).toContain('no worker has reported')
  })
  it('shows no badge while the trade is watched', async () => {
    answers = replies
    watch = 'active'
    const w = await open(component, path, meta)
    expect(badges(w)).toHaveLength(0)
  })
})

describe('Plan watch state word', () => {
  const line = (key, section, state) => ({ key, kind: 'target', section, label: key, unit: 'pnl_rupees', fires_at: '1200.00', now: '350.00',
    distance_rs: '850.00', distance_pct: '70.83', state, reason: null })
  const reply = { strategy_id: 7, as_of: '2026-11-06T05:10:00Z', as_of_text: 'As of 10:40:00 AM IST', plan_state: 'planned', no_plan_text: null,
    armed_heading: null, paused: null, lines: [line('T-07', 'plan', 'watching'), line('T-01', 'plan', 'fired')] }
  const states = async (unwatched) => {
    answers = { '/strategies/7/plan-watch': reply }
    const w = mount(PlanWatch, { props: { strategyId: 7, unwatched } })
    wrappers.push(w)
    await flushPromises()
    return w.findAll('[data-testid="pw-state"]').map((s) => s.text())
  }
  it('never says "Watching" for a trade the worker is not watching; a fired line stays fired', async () => {
    expect(await states(true)).toEqual(['Paused', 'Fired'])
  })
  it('says "Watching" for a watched trade', async () => {
    expect(await states(false)).toEqual(['Watching', 'Fired'])
  })
})
