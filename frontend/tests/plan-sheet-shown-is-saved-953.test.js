// Issue 953, browser walk on a slowed connection: what the plan sheet shows when Save is pressed is what gets saved. (1) Stop typed 30 while the
// levels read was out: "Stop (Rs) 1735.50" (the figure of 50 %) stayed beside it and 30 % was stored. (2) Stop typed 10 while the save of 25 was
// out: the sheet closed showing 10, and 25 was stored.
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'

let answers = {}
const never = () => new Promise(() => {})
vi.mock('@/services/api', async (importActual) => {
  const actual = await importActual()
  const respond = (method, url) => {
    const a = answers[`${method} ${url}`]
    return a === undefined ? never() : Promise.resolve({ data: a })
  }
  return { ...actual, default: { get: (u) => respond('GET', u), post: (u) => respond('POST', u), put: (u) => respond('PUT', u) } }
})
import AdjustPlanSheet from '@/components/strategy/AdjustPlanSheet.vue'

const LABELS = { title: 'Plan', playbook: 'Playbook', target: 'Target', stop: 'Stop', target_rupees: 'Target (Rs)', stop_rupees: 'Stop (Rs)',
  max_adjustments: 'Max adjustments', time_exit: 'Time exit', customise: 'Customise triggers', use_as_is: 'Use as is', save: 'Save plan', close: 'Close' }
const PREFILL = { playbook_id: 9, target: '50', stop: '50', target_rupees: '1514.50', stop_rupees: '1735.50', max_adjustments: 2, time_exit: null,
  target_words: '50 % of max profit', stop_words: '50 % of max loss', target_rupee_words: 'Rs 1514.50', stop_rupee_words: 'Rs 1735.50',
  stop_warning: 'old warning', target_source: 'percent', stop_source: 'percent' }
const ANSWER = { strategy_id: 71, type: 'ic', type_name: 'Iron condor', generic: false, generic_text: null,
  playbooks: [{ id: 9, name: 'Mine', type: 'ic', type_name: 'Iron condor', is_system: false, draft: false, active: true }], plan: null, prefill: PREFILL, labels: LABELS }
const PATH = '/strategies/71/adjustment-plan'
const t = (w, id) => w.find(`[data-testid="${id}"]`)
const mounted = []
afterEach(() => { mounted.splice(0).forEach((w) => w.unmount()) })
beforeEach(() => { answers = { [`GET ${PATH}`]: ANSWER } })
async function sheet() {
  const w = mount(AdjustPlanSheet, { attachTo: document.body, props: { open: true, strategyId: 71, edit: true } })
  await flushPromises()
  mounted.push(w)
  return w
}

describe('953: the plan sheet shows nothing it is not going to save', () => {
  for (const [level, typedBox, other] of [['stop', 'plan-stop', 'plan-stop-rupees'], ['target', 'plan-target', 'plan-target-rupees']]) {
    for (const [from, to] of [[typedBox, other], [other, typedBox]]) {
      it(`${level}: typing in ${from} empties the server-filled ${to} and its words while the levels read is out`, async () => {
        const side = from.endsWith('-rupees') ? 'rupees' : 'percent' // the box the plan was typed in is the editable one on open
        answers[`GET ${PATH}`] = { ...ANSWER, prefill: { ...PREFILL, target_source: side, stop_source: side } }
        const w = await sheet()
        expect(t(w, to).element.value).not.toBe('')
        await t(w, from).setValue('30')
        await flushPromises()
        expect(t(w, from).element.value).toBe('30')
        expect(t(w, to).element.value).toBe('')
        expect(w.text()).not.toContain(`${level === 'stop' ? '1735.50' : '1514.50'}`)
        expect(w.text()).not.toContain(`50 % of max ${level === 'stop' ? 'loss' : 'profit'}`)
      })
    }
  }
  it('no box can be changed while the save is out', async () => {
    const w = await sheet()
    await t(w, 'plan-save').trigger('click') // PUT never answers
    await flushPromises()
    for (const id of ['plan-target', 'plan-target-rupees', 'plan-stop', 'plan-stop-rupees', 'plan-max', 'plan-time', 'plan-time-on']) {
      expect(t(w, id).element.closest('fieldset[disabled]'), id).not.toBe(null) // jsdom does not pass a fieldset's disabled down
    }
  })
})
