// #787 follow-up: after a reached stop the leg has no stop. The panel says so on that leg (real position), so nobody
// believes they are still protected. A new armed stop removes the line. Expected texts are written here.
import { describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'

let list = []
vi.mock('@/services/api', async (importActual) => {
  const actual = await importActual()
  return { ...actual, default: { get: (u) => (u.endsWith('/triggers') ? Promise.resolve({ data: { triggers: list } }) : Promise.reject({ status: 404, parts: null })), post: () => Promise.reject({ status: 404 }), delete: () => Promise.reject({ status: 404 }) } }
})
import PaperStops from '@/components/strategy/PaperStops.vue'

const FIRED = '2026-12-23T04:45:00Z' // 10:15:00 IST
const trig = (over = {}) => ({ id: 7, strategy_id: 48, kind: 'leg_stop', direction: 'above', level: '100.00', level_text: '100.00', contract_id: 'C1',
  contract_text: 'NIFTY 24500 CE', underlying: 'NIFTY', state: 'fired', fired_at: FIRED, created_at: FIRED, cancelled_at: null, ...over })
const legs = [{ index: 0, label: 'Sell 24500 CE', contractId: 'C1' }, { index: 1, label: 'Buy 24700 CE', contractId: 'C2' }]
const open = async (kind) => {
  const w = mount(PaperStops, { props: { strategyId: 48, underlying: 'NIFTY', legs, kind } })
  await flushPromises()
  return w
}

describe('a reached stop on a real position', () => {
  it('the leg says it has no stop now, and only that leg', async () => {
    list = [trig()]
    const w = await open('real')
    expect(w.get('[data-testid="stop-gone-0"]').text()).toBe('No stop on this leg now. Its stop was reached at 10:15:00 IST and will not fire again.')
    expect(w.find('[data-testid="stop-gone-1"]').exists()).toBe(false)
    w.unmount()
  })
  it('a new armed stop on the leg removes the line', async () => {
    list = [trig(), trig({ id: 8, state: 'armed', fired_at: null })]
    const w = await open('real')
    expect(w.find('[data-testid="stop-gone-0"]').exists()).toBe(false)
    w.unmount()
  })
  it('a reached conditional exit with none armed says so', async () => {
    list = [trig({ kind: 'conditional_exit', contract_id: null })]
    const w = await open('real')
    expect(w.get('[data-testid="ce-gone"]').text()).toBe('No conditional exit now. The last one was reached at 10:15:00 IST and will not fire again.')
    w.unmount()
  })
  it('a paper position shows neither line', async () => {
    list = [trig(), trig({ id: 9, kind: 'conditional_exit', contract_id: null })]
    const w = await open('paper')
    expect(w.find('[data-testid="stop-gone-0"]').exists()).toBe(false)
    expect(w.find('[data-testid="ce-gone"]').exists()).toBe(false)
    w.unmount()
  })
})
