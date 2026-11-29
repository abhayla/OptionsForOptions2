// Lane F2 (coordinator 29 Nov, W-30 front half; Lane B3 a40c2053b now sends `fires_at` on a not-checked row): the Plan watch row of a stop that is
// not being checked prints the stop's stored level in "Fires at" beside the state "Not checked" and the server's reason; "Now" and "Distance" stay dashes.
// Real case: weekly trade #1, market closed: stop 45 % = Rs 731.25, prices stale. A row the server sends WITHOUT fires_at still prints the dash.
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'

let reply
vi.mock('@/services/api', async (importActual) => {
  const actual = await importActual()
  return { ...actual, default: { get: () => Promise.resolve({ data: reply }) } }
})
import PlanWatch from '@/components/strategy/PlanWatch.vue'
import { resetPlanWatchQueueForTests } from '@/lib/planWatchQueue'

const REASON = 'No adjustment opportunity checked: prices stale or missing.'
const row = (over = {}) => ({ key: 'T-06', kind: 'stop', section: 'plan', label: 'Stop: not being checked: ' + REASON, unit: 'pnl_rupees', fires_at: '-731.25',
  now: null, distance_rs: null, distance_pct: null, state: 'not_computable', reason: REASON, ...over })
const SERVER = (lines) => ({ strategy_id: 7, as_of: '2026-11-27T10:00:00Z', as_of_text: 'As of 15:29:58 IST', plan_state: 'planned', no_plan_text: null, armed_heading: null, paused: null, lines })
const mounted = []
beforeEach(() => { resetPlanWatchQueueForTests() })
afterEach(() => { mounted.splice(0).forEach((w) => w.unmount()) })
async function show(lines) {
  reply = SERVER(lines)
  const w = mount(PlanWatch, { props: { strategyId: 7 } })
  mounted.push(w)
  await flushPromises()
  return w.get('[data-testid="plan-watch-line"]')
}

describe('W-30: a not-checked stop keeps its level in the Plan watch row', () => {
  it('fires_at sent: the level with its unit, state Not checked, the server\'s reason, no figure invented for Now or Distance', async () => {
    const r = await show([row()])
    expect(r.get('[data-testid="pw-fires"]').text()).toBe('−₹731.25')
    expect(r.get('[data-testid="pw-state"]').text()).toContain('Not checked')
    expect(r.get('[data-testid="pw-now"]').text()).toBe('—')
    expect(r.get('[data-testid="pw-distance"]').text()).toBe('—')
  })
  it('fires_at absent (an older server): the dash, never a made-up level', async () => {
    const r = await show([row({ fires_at: null })])
    expect(r.get('[data-testid="pw-fires"]').text()).toBe('—')
  })
})
