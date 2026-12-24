// ADR-257: the tick box "also close its wing" shows only where the server says there is a wing, ticked as the server says;
// the save sends the tick; an armed stop prints the server's line of what it closes.
import { describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'

let answer = {}
const post = vi.fn(() => Promise.resolve({ data: answer }))
vi.mock('@/services/api', async (importActual) => {
  const actual = await importActual()
  return { ...actual, default: { get: (u) => (u.endsWith('/triggers') ? Promise.resolve({ data: answer }) : Promise.reject({ status: 404, parts: null })), post: (...a) => post(...a), delete: () => Promise.reject({ status: 404 }) } }
})
import PaperStops from '@/components/strategy/PaperStops.vue'

const legs = [{ index: 0, label: 'Sell 24950 CE', contractId: '46' }, { index: 1, label: 'Buy 25050 CE', contractId: '47' }]
const wing = { contract_id: 46, label: 'also close its wing (NIFTY 17 Nov 25050 CE)', default: true }
const open = async () => {
  const w = mount(PaperStops, { props: { strategyId: 89, underlying: 'NIFTY', legs } })
  await flushPromises()
  return w
}
const save = async (w, i) => {
  await w.get(`[data-testid="stop-level-${i}"]`).setValue('120')
  await w.get(`[data-testid="stop-save-${i}"]`).trigger('click')
  await flushPromises()
  return post.mock.calls.at(-1)[1]
}

describe('close its wing', () => {
  it('shows the box ticked on the leg the server names only, and sends the tick', async () => {
    answer = { triggers: [], wings: [wing] }
    const w = await open()
    expect(w.get('[data-testid="stop-wing-0"]').text()).toBe(wing.label)
    expect(w.get('[data-testid="stop-wing-box-0"]').element.checked).toBe(true)
    expect(w.find('[data-testid="stop-wing-1"]').exists()).toBe(false)
    expect((await save(w, 0)).close_wing).toBe(true)
    await w.get('[data-testid="stop-wing-box-0"]').setValue(false)
    expect((await save(w, 0)).close_wing).toBe(false)
    expect('close_wing' in (await save(w, 1))).toBe(false)
    w.unmount()
  })
  it('shows no box when the server names no wing, and the armed line prints what it closes', async () => {
    const at = '2026-11-06T08:40:00Z'
    answer = { triggers: [{ id: 3, kind: 'leg_stop', direction: 'above', level: '120.00', level_text: '120.00', contract_id: 46, state: 'armed', created_at: at, closes_text: 'Closes NIFTY 17 Nov 24950 CE only.' }] }
    const w = await open()
    expect(w.find('[data-testid="stop-wing-0"]').exists()).toBe(false)
    expect(w.get('[data-testid="trigger-closes"]').text()).toBe('Closes NIFTY 17 Nov 24950 CE only.')
    w.unmount()
  })
})
