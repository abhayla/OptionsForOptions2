// Lane F2 item 2 (I-208, D-TG-4): the plan sheet saved "Stop 9 %" beside "Stop (Rs) 500" (500 is 3.44 % of the base) with no
// message. Cause: Save sent only the box last edited, so the server never saw the second box. When the server could not
// work out the other box (no levels reply), both boxes hold what the user typed: both are sent and the server names the clash.
// Same for Target / Target (Rs). A box the server filled in is never sent beside the typed one.
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'

const calls = []
let answers = {}
vi.mock('@/services/api', async (importActual) => {
  const actual = await importActual()
  const respond = (method, url, body) => {
    calls.push({ method, url, body })
    const a = answers[`${method} ${url}`]
    if (a === undefined) return Promise.reject({ message: 'no answer', parts: null, status: 404 })
    if (a && a.__reject) return Promise.reject(a.__reject)
    return Promise.resolve({ data: a })
  }
  return { ...actual, default: { get: (u) => respond('GET', u), post: (u, b) => respond('POST', u, b), put: (u, b) => respond('PUT', u, b) } }
})
import AdjustPlanSheet from '@/components/strategy/AdjustPlanSheet.vue'

const LABELS = { title: 'Plan', playbook: 'Playbook', target: 'Target', stop: 'Stop', target_rupees: 'Target (Rs)', stop_rupees: 'Stop (Rs)',
  max_adjustments: 'Max adjustments', time_exit: 'Time exit', customise: 'Customise triggers', use_as_is: 'Use as is', save: 'Save plan', close: 'Close' }
const PLAYBOOKS = [{ id: 9, name: 'Mine', type: 'ic', type_name: 'Iron condor', is_system: false, draft: false, active: true }]
const PREFILL = { playbook_id: 9, target: '50', stop: '50', max_adjustments: 2, time_exit: null, target_words: '', stop_words: '',
  target_source: 'percent', stop_source: 'percent' }
const ANSWER = { strategy_id: 70, type: 'ic', type_name: 'Iron condor', generic: false, generic_text: null, playbooks: PLAYBOOKS,
  plan: null, prefill: PREFILL, labels: LABELS }
const PATH = '/strategies/70/adjustment-plan'
const NONE = { target: null, stop: null }
const t = (w, id) => w.find(`[data-testid="${id}"]`)
const mounted = []
afterEach(() => { mounted.splice(0).forEach((w) => w.unmount()) })
beforeEach(() => { calls.length = 0; answers = { [`GET ${PATH}`]: ANSWER } })
async function sheet() {
  const w = mount(AdjustPlanSheet, { attachTo: document.body, props: { open: true, strategyId: 70, edit: true } })
  await flushPromises()
  mounted.push(w)
  return w
}

describe('both boxes of a pair typed, the server could not fill either: both are sent and the server names the clash', () => {
  // TR-074: two boxes of one level the user typed are never sent: Save is blocked with one visible line, both typed values stay
  for (const [level, pct, rs, p, r] of [['stop', 'plan-stop', 'plan-stop-rupees', '9', '500'], ['target', 'plan-target', 'plan-target-rupees', '30', '900']]) {
    it(`${level} ${p} % beside ${level} (Rs) ${r} -> Save is blocked with the clash line, the typed values stay, nothing is sent`, async () => {
      answers[`GET ${PATH}/levels?${level}=${p}&playbook_id=9`] = NONE
      answers[`GET ${PATH}/levels?${level}_rupees=${r}&playbook_id=9`] = NONE
      const w = await sheet()
      await t(w, pct).setValue(p)
      await flushPromises()
      await t(w, rs).setValue(r)
      await flushPromises()
      expect(t(w, 'plan-levels-clash').text()).toBe('Both boxes of one level are filled in. Clear one of them to save.')
      expect(t(w, 'plan-save').element.disabled).toBe(true)
      await t(w, 'plan-save').trigger('click')
      await flushPromises()
      expect(calls.find((c) => c.method === 'PUT')).toBeUndefined()
      expect(t(w, pct).element.value).toBe(p)
      expect(t(w, rs).element.value).toBe(r)
      await t(w, pct).setValue('') // clearing one box resolves it: the other typed box stays and is the one sent
      await flushPromises()
      expect(t(w, rs).element.value).toBe(r)
      expect(w.find('[data-testid="plan-levels-clash"]').exists()).toBe(false)
    })
  }
})

describe('a box the server filled in is never sent beside the typed one (unchanged rule)', () => {
  it('Stop (Rs) 400 typed, percent filled from the reply: only stop_rupees is sent', async () => {
    answers[`GET ${PATH}/levels?stop_rupees=400&playbook_id=9`] = { target: null, stop: { percent: '15.38', rupees: '400.00', per_lot: '200.00',
      words: '15.38 % of max loss', rupee_words: 'Rs 400.00', warning: null } }
    answers[`PUT ${PATH}`] = ANSWER
    const w = await sheet()
    await t(w, 'plan-stop-rupees').setValue('400')
    await flushPromises()
    expect(t(w, 'plan-stop').element.value).toBe('15.38')
    await t(w, 'plan-save').trigger('click')
    await flushPromises()
    const put = calls.find((c) => c.method === 'PUT')
    expect(put.body.stop_rupees).toBe('400')
    expect('stop' in put.body).toBe(false)
  })

  it('percent typed (server fills the rupee box): the rupee box is read-only with the one reason line, nothing typed is lost', async () => {
    answers[`GET ${PATH}/levels?stop=9&playbook_id=9`] = { target: null, stop: { percent: '9.00', rupees: '500.00', per_lot: null,
      words: '9.00 % of max loss', rupee_words: 'Rs 500.00', warning: null } }
    answers[`PUT ${PATH}`] = ANSWER
    const w = await sheet()
    await t(w, 'plan-stop').setValue('9')
    await flushPromises()
    expect(t(w, 'plan-stop-rupees').element.value).toBe('500.00')
    expect(t(w, 'plan-stop-rupees').element.disabled).toBe(true)
    expect(t(w, 'plan-stop').element.disabled).toBe(false)
    expect(t(w, 'plan-derived-reason').text()).toBe('The greyed box is worked out from the box you typed. To type in it, clear the box you typed.')
    await t(w, 'plan-save').trigger('click')
    await flushPromises()
    const put = calls.find((c) => c.method === 'PUT')
    expect(put.body.stop).toBe('9')
    expect('stop_rupees' in put.body).toBe(false)
  })
})

// Case taken from Lane FJ2's handoff test (plan-pair-stale-fj2-1128): the first box got a server figure for the other box, the second box then gets none:
// the box the server filled earlier must not stay on screen as if it matched the new figure.
describe('a server-filled box is not left stale beside a new typed figure the server could not match', () => {
  for (const [level, pct, rs] of [['stop', 'plan-stop', 'plan-stop-rupees'], ['target', 'plan-target', 'plan-target-rupees']]) {
    it(`${level}: % typed 9 (Rs filled by the server, read-only), % cleared, then Rs typed 500 with no figure: Save sends only the Rs box`, async () => {
      answers[`GET ${PATH}/levels?${level}=9&playbook_id=9`] = { target: null, stop: null, [level]: { percent: '9.00', rupees: '1309.00', per_lot: '654.50', words: '9.00 %', rupee_words: 'Rs 1309.00' } }
      answers[`GET ${PATH}/levels?${level}_rupees=500&playbook_id=9`] = NONE
      answers[`PUT ${PATH}`] = ANSWER
      const w = await sheet()
      await t(w, pct).setValue('9')
      await flushPromises()
      expect(t(w, rs).element.value).toBe('1309.00')
      expect(t(w, rs).element.disabled).toBe(true) // TR-074: the server-filled box is read-only until the typed box is cleared
      await t(w, pct).setValue('')
      await flushPromises()
      expect(t(w, rs).element.value).toBe('')
      await t(w, rs).setValue('500')
      await flushPromises()
      expect(t(w, pct).element.value).toBe('')
      await t(w, 'plan-save').trigger('click')
      await flushPromises()
      const put = calls.find((c) => c.method === 'PUT')
      expect(put.body[`${level}_rupees`]).toBe('500')
      expect(level in put.body).toBe(false)
    })
  }
})

