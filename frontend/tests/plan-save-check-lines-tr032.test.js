// TR-032 (2 Dec 2026, 13:1x): stop 50 -> 45 saved, and the Plan block showed the old "50 %" for about 10 seconds: the card
// prints the RULE CHECK's stop line, and that line was read before the save. A check read that started before a save of this
// strategy is not the saved plan's: its lines go at the save, the check is read again at once, and an older answer is dropped.
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'

let checks = [] // successive answers of GET .../adjustment-check: a value, or an Error to reject with
let checkCalls = 0
let pending = null // when set, the next check read waits for it
const answer = (url) => {
  if (url === '/strategies/7/tracking') return Promise.resolve({ data: TRACK })
  if (url === '/strategies/7/adjustment-check') {
    const a = checks[Math.min(checkCalls, checks.length - 1)]
    checkCalls += 1
    const out = () => (a instanceof Error ? Promise.reject(a) : Promise.resolve({ data: a }))
    return pending ? pending.then(out) : out()
  }
  if (url.startsWith('/strategies/7/adjustment-plan')) return Promise.resolve({ data: PLAN })
  return Promise.reject({ status: 404, parts: null })
}
vi.mock('@/services/api', async (importActual) => {
  const actual = await importActual()
  return { ...actual, default: { get: (u) => answer(u), post: (u) => answer(u), put: (u) => answer(u) } }
})
import TrackingPanel from '@/components/strategy/TrackingPanel.vue'
import { TRACKING_REFRESH_MS } from '@/lib/tracking'
import { markSaved } from '@/lib/planSaveClock'

let TRACK = { strategy_id: 7, state: 'LIVE', paper_pnl: '195.00', paper_pnl_text: '+195.00', as_of: null, legs: [], detections: [] }
const LABELS = { plan_entry: 'Plan', playbook: 'Playbook', target: 'Target', stop: 'Stop', max_adjustments: 'Max adjustments', time_exit: 'Time exit',
  edit: 'Edit plan', no_plan: 'No plan: nothing is watched for this strategy', set_plan: 'Set plan' }
const PLAN = { strategy_id: 7, type: 'ic', type_name: 'Iron condor', generic: false, generic_text: null, labels: LABELS, plan: null,
  playbooks: [{ id: 9, name: 'Mine', type: 'ic', type_name: 'Iron condor', is_system: false, draft: false, active: true }], prefill: { playbook_id: 9 } }

const AS_OF_1 = 'As of 13:05:00 IST'
const AS_OF_2 = 'As of 13:05:05 IST'
const flag = (pct, over = {}) => ({ kind: 'flag', rule_id: 'R-stop', trigger_id: 'T-06', cmp: 'ge', value: pct, threshold: '50.0000', reason: null,
  wording: 'Your rule was triggered', condition: `Loss as % of max loss: ${pct} % (rule 5 %)`, suggestion_id: 11, note: null,
  stop_text: `Stop reached: loss now ₹1,234.00 (${pct} % of max loss); stop line ₹2,980.00 (5 % of max loss); seen by the check at 12:58 IST`, ...over })
const row = (rule_id, text, state = 'checked', over = {}) => ({ rule_id, trigger_id: rule_id, threshold: '40.0000', amount: null, later: [],
  tightened_by: null, state, reason: null, text, after: null, reason_code: null, ...over })
const check = (over = {}) => ({ strategy_id: 7, as_of: '2026-11-13T07:35:00Z', as_of_text: AS_OF_1, strategy_type: 'ic', type_name: 'Iron condor',
  playbook: { source: 'system', id: 1, status: null, draft: false }, stage: { name: null, index: null }, withheld: null, results: [],
  limits: [row('T-07', 'Target: profit of 40 % of max profit, before charges')], paused: null, ...over })

const mounted = []
const t = (w, id) => w.find(`[data-testid="${id}"]`)
async function panel() {
  const w = mount(TrackingPanel, { props: { savedId: 7, legs: [] } })
  mounted.push(w)
  await flushPromises()
  return w
}
const tick = async () => { await vi.advanceTimersByTimeAsync(TRACKING_REFRESH_MS) }
beforeEach(() => { vi.useFakeTimers(); checks = []; checkCalls = 0; pending = null
  TRACK = { strategy_id: 7, state: 'LIVE', paper_pnl: '195.00', paper_pnl_text: '+195.00', as_of: null, legs: [], detections: [] } })
afterEach(() => { mounted.splice(0).forEach((w) => w.unmount()); vi.useRealTimers() })

const stopCheck = (pct) => check({ limits: [row('T-06', `Stop: loss of ${pct} % of max loss`)] })

describe('TR-032: after a plan save the Plan block never shows the old stop', () => {
  it('the old line goes at the save and the new one is read at once, without waiting for the refresh', async () => {
    checks = [stopCheck(50), stopCheck(45)]
    const w = await panel()
    expect(t(w, 'plan-entry-limit-T-06').text()).toContain('50 %')
    let release
    pending = new Promise((r) => { release = r })
    markSaved(7)
    await flushPromises()
    expect(checkCalls).toBe(2)
    expect(w.text()).not.toContain('50 %')
    expect(t(w, 'plan-entry-limits-loading').exists()).toBe(true)
    release()
    await flushPromises()
    expect(t(w, 'plan-entry-limit-T-06').text()).toContain('45 %')
  })

  it('a check read begun before the save and answered after it does not put the old line back', async () => {
    checks = [stopCheck(50), stopCheck(50), stopCheck(45)]
    const w = await panel()
    let releaseOld
    pending = new Promise((r) => { releaseOld = r })
    await tick() // the background read is now out, with the old plan
    expect(checkCalls).toBe(2)
    pending = null
    markSaved(7)
    await flushPromises()
    releaseOld()
    await flushPromises()
    expect(t(w, 'plan-entry-limit-T-06').text()).toContain('45 %')
    expect(w.text()).not.toContain('50 %')
  })

  it('a save of another strategy changes nothing here', async () => {
    checks = [stopCheck(50)]
    const w = await panel()
    markSaved(8)
    await flushPromises()
    expect(checkCalls).toBe(1)
    expect(t(w, 'plan-entry-limit-T-06').text()).toContain('50 %')
  })
})

// Issue 919 item 1: after a save, a failed re-read must not say "Nothing was changed" beside the saved plan.
describe('919: a failed read after a plan save claims nothing about what was changed', () => {
  it('the rules line and the limit lines say only that they could not be read', async () => {
    checks = [stopCheck(50), new Error('down')]
    const w = await panel()
    markSaved(7)
    await flushPromises()
    expect(t(w, 'rules-load-failed').text()).toBe('Could not read which rules have fired.')
    expect(t(w, 'plan-entry-limits-error').text()).toBe('Could not load the rules in force.')
    expect(w.text()).not.toContain('Nothing was changed')
  })
})

// Issue 919 item 4: a fired "Stop reached" line is a recorded fact; a save does not hide it while the check is out.
describe('919: a fired stop line stays through a plan save until the check answers', () => {
  const fired = () => check({ results: [flag('61.0000')] })
  const line = (w) => t(w, 'playbook-flag-stop')

  it('it stays while the re-read is out and goes when the answer no longer carries it', async () => {
    checks = [fired(), stopCheck(45)]
    const w = await panel()
    expect(line(w).text()).toContain('Stop reached')
    let release
    pending = new Promise((r) => { release = r })
    markSaved(7)
    await flushPromises()
    expect(line(w).text()).toContain('Stop reached')
    markSaved(7) // a second save before the answer
    await flushPromises()
    expect(line(w).text()).toContain('Stop reached')
    release()
    await flushPromises()
    expect(line(w).exists()).toBe(false)
  })

  it('it stays when the re-read after the save fails', async () => {
    checks = [fired(), new Error('down')]
    const w = await panel()
    markSaved(7)
    await flushPromises()
    expect(line(w).text()).toContain('Stop reached')
    expect(t(w, 'rules-load-failed').exists()).toBe(true)
  })

  it('a later background read that answers replaces the held line', async () => {
    checks = [fired(), new Error('down'), stopCheck(45)]
    const w = await panel()
    markSaved(7)
    await flushPromises()
    await tick()
    await flushPromises()
    expect(line(w).exists()).toBe(false)
  })
})

describe('919: once the trade is exited the held stop line and the failure line go', () => {
  it('a save, a failed check read, then the exit', async () => {
    checks = [check({ results: [flag('61.0000')] }), new Error('down')]
    const w = await panel()
    markSaved(7)
    await flushPromises()
    expect(t(w, 'playbook-flag-stop').exists()).toBe(true)
    TRACK = { ...TRACK, state: 'EXITED' }
    await tick()
    await flushPromises()
    expect(t(w, 'playbook-flag-stop').exists()).toBe(false)
    expect(t(w, 'rules-load-failed').exists()).toBe(false)
  })
})
