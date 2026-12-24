// Issue 953 walk: on a slow connection the plan sheet and the stops panel stay editable while a request is out. Neither may
// store, or drop, a level other than the one on screen.
import { describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'

let get = () => Promise.resolve({ data: { triggers: [] } })
let post = () => Promise.resolve({ data: { triggers: [] } })
vi.mock('@/services/api', async (importActual) => ({ ...(await importActual()), default: { get: (u) => get(u), post: (u, b) => post(u, b), put: (u, b) => post(u, b) } }))
import PaperStops from '@/components/strategy/PaperStops.vue'
import AdjustPlanSheet from '@/components/strategy/AdjustPlanSheet.vue'

const t = (w, id) => w.find(`[data-testid="${id}"]`)

describe('a level typed while the save of an earlier one is out', () => {
  it('stays in its box: the reply clears only the text it sent', async () => {
    for (const [box, button] of [['stop-level-7', 'stop-save-7'], ['ce-above', 'ce-save']]) {
      let answer
      post = () => new Promise((resolve) => { answer = resolve })
      const w = mount(PaperStops, { props: { strategyId: 48, legs: [{ index: 7, label: 'NIFTY 23200 PE', contractId: '7' }] } })
      await flushPromises()
      await t(w, box).setValue('150')
      await t(w, button).trigger('click')
      await t(w, box).setValue('200')
      answer({ data: { triggers: [] } })
      await flushPromises()
      expect(t(w, box).element.value).toBe('200')
      w.unmount()
    }
  })
})

describe('a playbook picked in the plan sheet and not read yet', () => {
  it('cannot be saved as the one picked before it', async () => {
    const labels = { title: 'Plan', playbook: 'Playbook', use_as_is: 'Use as is', save: 'Save plan', close: 'Close' }
    const playbooks = [9, 10].map((id) => ({ id, name: `P${id}`, draft: false, active: true }))
    const read = { generic: false, playbooks, plan: null, prefill: { playbook_id: 9, target: '50', stop: '50' }, labels }
    get = (u) => (u.includes('playbook_id=10') ? new Promise(() => {}) : Promise.resolve({ data: u.endsWith('/adjustment-plan') ? read : {} }))
    const w = mount(AdjustPlanSheet, { attachTo: document.body, props: { open: true, strategyId: 70, edit: true } })
    await flushPromises()
    await t(w, 'plan-playbook').setValue('10')
    await flushPromises()
    expect(t(w, 'plan-save').element.disabled).toBe(true)
    expect(t(w, 'plan-use-as-is').element.disabled).toBe(true)
    w.unmount()
  })
})
