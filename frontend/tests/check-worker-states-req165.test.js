// REQ-165 AC-6 (and REQ-115 AC-6, ADR-309): the trade page shows the background worker's own check. Not watching = the server's paused
// badge and reason; no check of the strategy as it is now = the server's sentence; an open alert row stays in every state; the plan
// card never reads "could not load" for these states. Every sentence is the server's.
import { afterEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'

let reply = null
const TRACK = { strategy_id: 7, state: 'LIVE', paper_pnl: '195.00', paper_pnl_text: '+195.00', as_of: null, legs: [], detections: [] }
const LABELS = { plan_entry: 'Plan', playbook: 'Playbook', target: 'Target', stop: 'Stop', max_adjustments: 'Max adjustments', time_exit: 'Time exit',
  edit: 'Edit plan', no_plan: 'No plan', set_plan: 'Set plan' }
const PLAN = { strategy_id: 7, type: 'ic', type_name: 'Iron condor', generic: false, generic_text: null, labels: LABELS, plan: null,
  playbooks: [{ id: 9, name: 'Mine', type: 'ic', type_name: 'Iron condor', is_system: false, draft: false, active: true }], prefill: { playbook_id: 9 } }
const answer = (url) => {
  if (url === '/strategies/7/tracking') return Promise.resolve({ data: TRACK })
  if (url === '/strategies/7/adjustment-check') return Promise.resolve({ data: reply })
  if (url.startsWith('/strategies/7/adjustment-plan')) return Promise.resolve({ data: PLAN })
  return Promise.reject({ status: 404, parts: null })
}
vi.mock('@/services/api', async (importActual) => {
  const actual = await importActual()
  return { ...actual, default: { get: (u) => answer(u), post: (u) => answer(u), put: (u) => answer(u) } }
})
import TrackingPanel from '@/components/strategy/TrackingPanel.vue'

const PAUSED = { strategy_id: 7, watch_state: 'paused', reason: 'workers_down', badge_text: 'Monitoring paused', health_text: 'Health unknown',
  reason_text: 'Not being watched: no worker has reported in the last 2 minutes.', since_at: null, since_text: null }
const FIRED = { kind: 'flag', rule_id: 'T-06', trigger_id: 'T-06', cmp: 'ge', value: '7.4600', threshold: '5.0000', reason: null,
  wording: 'Your rule was triggered', condition: 'Loss as % of max loss: 7.46 % (rule 5 %)', suggestion_id: 11, fired_at: '2026-11-13T07:28:00Z' }
const WATCH = { kind: 'flag', rule_id: 'watch.level.above', trigger_id: 'watch.level.above', cmp: 'ge', value: '23400.0000', threshold: '23300.0000', reason: null,
  wording: 'Your rule was triggered', condition: 'Spot reaches: 23400.0000 (rule 23300.0000)', suggestion_id: 12 }
const check = (over = {}) => ({ strategy_id: 7, as_of: null, as_of_text: null, strategy_type: 'ic', type_name: 'Iron condor',
  playbook: { source: 'plan', id: 1, status: null, draft: false }, stage: { name: null, index: null }, withheld: null, results: [], limits: [],
  paused: null, monitoring: null, not_checked_text: null, ...over })

const mounted = []
const t = (w, id) => w.find(`[data-testid="${id}"]`)
async function panel(props = {}) {
  const w = mount(TrackingPanel, { props: { savedId: 7, legs: [], ...props } })
  mounted.push(w)
  await flushPromises()
  return w
}
afterEach(() => { mounted.splice(0).forEach((w) => w.unmount()) })

describe('the screen shows the worker\'s check, or says why there is none', () => {
  it('worker down: the paused badge and reason, the open alert stays, no as-of, and the plan card says why instead of "could not load"', async () => {
    reply = check({ monitoring: PAUSED, results: [FIRED] })
    const w = await panel()
    expect(t(w, 'monitoring-badge').text()).toContain('Monitoring paused')
    expect(t(w, 'monitoring-reason').text()).toBe(PAUSED.reason_text)
    expect(t(w, 'playbook-flag-condition').text()).toContain('7.46 %')
    expect(t(w, 'playbook-flag-time').exists()).toBe(true)
    expect(t(w, 'check-as-of').exists()).toBe(false)
    expect(t(w, 'plan-entry-limits-paused').text()).toBe(PAUSED.reason_text)
    expect(t(w, 'plan-entry-limits-retry').exists()).toBe(false)
  })

  it('worker alive, not checked yet: the server\'s one sentence, here and on the plan card', async () => {
    reply = check({ not_checked_text: 'Not checked yet.' })
    const w = await panel()
    expect(t(w, 'check-not-checked').text()).toBe('Not checked yet.')
    expect(t(w, 'plan-entry-limits-paused').text()).toBe('Not checked yet.')
    expect(t(w, 'monitoring-badge').exists()).toBe(false)
  })

  it('a result shown while not watching (market closed): the lines, their own as-of and the badge', async () => {
    reply = check({ monitoring: { ...PAUSED, reason: 'market_closed', reason_text: 'The market is closed.' }, as_of: '2026-11-13T10:00:00Z',
      as_of_text: 'As of 15:30:00 IST', limits: [{ rule_id: 'T-07', trigger_id: 'T-07', state: 'checked', text: 'Target: 40 %', reason: null }] })
    const w = await panel()
    expect(t(w, 'check-as-of').text()).toBe('As of 15:30:00 IST')
    expect(t(w, 'plan-entry-limit-T-07').text()).toBe('Target: 40 %')
    expect(t(w, 'monitoring-reason').text()).toBe('The market is closed.')
  })

  it('a watched level the worker flagged is a flag row with its condition', async () => {
    reply = check({ as_of: '2026-11-13T07:35:00Z', as_of_text: 'As of 13:05:00 IST', results: [WATCH], playbook: { source: 'none' } })
    const w = await panel()
    expect(t(w, 'playbook-flag-condition').text()).toBe(WATCH.condition)
  })

  it('no Zerodha session (no strategy type): the open fired-stop row the server sends is still shown, with its time', async () => {
    reply = check({ strategy_type: null, type_name: null, monitoring: PAUSED, results: [FIRED] })
    const w = await panel()
    expect(t(w, 'playbook-flag-condition').text()).toBe(FIRED.condition)
    expect(t(w, 'review-adjustment').exists()).toBe(true)
    w.unmount()
    reply = check({ strategy_type: null, type_name: null, as_of: '2026-11-13T10:00:00Z', as_of_text: 'As of 15:30:00 IST', results: [FIRED] })
    expect(t(await panel(), 'check-as-of').text()).toBe('As of 15:30:00 IST')
  })

  it('a pause or no plan sends no as-of: the pause text, or "no rules", and no time line', async () => {
    reply = check({ paused: { until: '1030', text: 'Checks paused until 10:30 IST' }, results: [FIRED] })
    const w = await panel()
    expect(t(w, 'plan-entry-limits-paused').text()).toBe('Checks paused until 10:30 IST')
    expect(t(w, 'check-as-of').exists()).toBe(false)
    w.unmount()
    reply = check({ playbook: { source: 'none' } })
    const n = await panel()
    expect(t(n, 'plan-entry-limits-none').exists()).toBe(true)
    expect(t(n, 'check-as-of').exists()).toBe(false)
  })

  it('where the page already prints this trade\'s badge, the panel does not print a second one', async () => {
    reply = check({ monitoring: PAUSED })
    const w = await panel({ pageBadge: true })
    expect(t(w, 'monitoring-badge').exists()).toBe(false)
  })
})

// In-process feed (the default): no worker runs, the server sends the check it made itself AND the paused badge
describe('a check the server made itself while nothing is watching', () => {
  it('shows the rupee levels and the flag together with the badge', async () => {
    reply = check({ monitoring: { ...PAUSED, reason: 'no_bus', reason_text: 'Not being watched here.' }, as_of: '2026-11-06T06:10:00Z',
      as_of_text: 'As of 11:40:00 IST', results: [FIRED],
      limits: [{ rule_id: 'T-06', trigger_id: 'T-06', state: 'checked', text: 'Stop: loss of 50 % of max loss (₹10,136.75)', reason: null }] })
    const w = await panel()
    expect(t(w, 'plan-entry-limit-T-06').text()).toContain('₹10,136.75')
    expect(t(w, 'plan-entry-limits-paused').exists()).toBe(false)
    expect(t(w, 'playbook-flag-condition').text()).toBe(FIRED.condition)
    expect(t(w, 'check-as-of').text()).toBe('As of 11:40:00 IST')
    expect(t(w, 'monitoring-badge').text()).toContain('Monitoring paused')
  })
})
