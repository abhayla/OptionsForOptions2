// ADR-330 (1): a plan whose trade has been adjusted since entry shows the server's line beside the unchanged stop, on the
// builder's Plan block and on the plan sheet where the stop is edited; a book change while the block is up reads the plan again.
import { afterEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'

let planBody
vi.mock('@/services/api', async (importActual) => {
  const actual = await importActual()
  return { ...actual, default: { get: () => Promise.resolve({ data: planBody }), post: () => Promise.reject(new Error('no')), put: () => Promise.reject(new Error('no')) } }
})
import PlanEntry from '@/components/strategy/PlanEntry.vue'
import AdjustPlanSheet from '@/components/strategy/AdjustPlanSheet.vue'

const LINE = 'This trade has been adjusted since entry.'
const LABELS = { plan_entry: 'Plan', playbook: 'Playbook', max_adjustments: 'Max adjustments', time_exit: 'Time exit', stop: 'Stop', target: 'Target', edit: 'Edit', title: 'Plan' }
const body = (adjusted) => ({ strategy_id: 209, type: 'ic', type_name: 'Iron condor', generic: false, generic_text: null, labels: LABELS,
  playbooks: [{ id: 9, name: 'Plan 9', is_system: false, draft: false, active: true }], prefill: { playbook_id: 9, stop: '50' },
  plan: { playbook_id: 9, playbook_name: 'Plan 9', stop: '50', target: '50', max_adjustments: 2, time_exit: null, adjusted_line: adjusted ? LINE : null } })
const mounted = []
afterEach(() => { mounted.splice(0).forEach((w) => w.unmount()); document.body.innerHTML = '' })
async function card(adjusted, props = {}) {
  planBody = body(adjusted)
  const w = mount(PlanEntry, { props: { strategyId: 209, checkStatus: 'failed', ...props } })
  mounted.push(w)
  await flushPromises()
  return w
}
const line = (w) => w.find('[data-testid="plan-entry-adjusted"]')

describe('adjusted since entry', () => {
  it('the Plan block shows the line with the stop, and none when not adjusted', async () => {
    const w = await card(true)
    expect(line(w).text()).toBe(LINE)
    expect(w.find('[data-testid="plan-entry-stop"]').text()).toBe('Stop: 50 %')
    expect(line(await card(false)).exists()).toBe(false)
  })
  it('a book change reads the plan again, so an order made on this page shows the line', async () => {
    const w = await card(false, { bookKey: 'a' })
    planBody = body(true)
    await w.setProps({ bookKey: 'b' })
    await flushPromises()
    expect(line(w).text()).toBe(LINE)
  })
  it('the plan sheet, where the stop is edited, shows the same line', async () => {
    planBody = body(true)
    mounted.push(mount(AdjustPlanSheet, { props: { open: true, strategyId: 209, edit: true }, attachTo: document.body }))
    await flushPromises()
    expect(document.body.querySelector('[data-testid="plan-sheet-adjusted"]').textContent).toBe(LINE)
  })
})
