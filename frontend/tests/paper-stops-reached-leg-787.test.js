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
const trig = (over = {}) => ({ id: 7, strategy_id: 48, kind: 'leg_stop', direction: 'above', level: '100.00', level_text: '100.00', contract_id: 46,
  contract_text: 'NIFTY 24500 CE', underlying: 'NIFTY', state: 'fired', fired_at: FIRED, created_at: FIRED, cancelled_at: null, ...over })
const legs = [{ index: 0, label: 'Sell 24500 CE', contractId: '46' }, { index: 1, label: 'Buy 24700 CE', contractId: '47' }]
const open = async (kind) => {
  const w = mount(PaperStops, { props: { strategyId: 48, underlying: 'NIFTY', legs, kind } })
  await flushPromises()
  return w
}

describe('a reached stop on a real position', () => {
  it('the leg says it has no stop now, and only that leg', async () => {
    list = [trig()]
    const w = await open('real')
    expect(w.get('[data-testid="stop-gone-0"]').text()).toMatch(/^No stop on this leg now\. Its stop was reached at .*10:15:00 IST\.$/)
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
    expect(w.get('[data-testid="ce-gone"]').text()).toMatch(/^No conditional exit now\. One was reached at .*10:15:00 IST\.$/)
    w.unmount()
  })
  it('a reached conditional exit also took the leg stops: each leg says so', async () => {
    list = [trig({ kind: 'conditional_exit', contract_id: null }), trig({ id: 8, state: 'cancelled' })]
    const w = await open('real')
    expect(w.get('[data-testid="stop-gone-0"]').text()).toContain('The conditional exit was reached at')
    expect(w.get('[data-testid="stop-gone-1"]').text()).toContain('The conditional exit was reached at')
    w.unmount()
  })
  it('a reached stop that waits to be set again says what it waits for', async () => {
    list = [trig({ waiting: true })]
    const w = await open('real')
    expect(w.get('[data-testid="stop-gone-0"]').text()).toBe('No stop on this leg now. It is set again once you continue (or after 5 minutes) and the price is below 100.00.')
    w.unmount()
  })
  it('says the wait the user chose, and no wait when it is 0 (ADR-358)', async () => {
    list = [trig({ waiting: true, waiting_minutes: 30 })]
    expect((await open('real')).get('[data-testid="stop-gone-0"]').text()).toBe('No stop on this leg now. It is set again once you continue (or after 30 minutes) and the price is below 100.00.')
    list = [trig({ waiting: true, waiting_minutes: 0 })]
    expect((await open('real')).get('[data-testid="stop-gone-0"]').text()).toBe('No stop on this leg now. It is set again once the price is below 100.00.')
  })

  it('once its alert is answered only the price is waited for', async () => {
    list = [trig({ waiting: true, waiting_continued: true })]
    const w = await open('real')
    expect(w.get('[data-testid="stop-gone-0"]').text()).toBe('No stop on this leg now. It is set again once the price is below 100.00.')
    w.unmount()
  })
  it('a waiting stop has a Cancel button, a stop that only fired does not', async () => {
    list = [trig({ waiting: true }), trig({ id: 8, contract_id: 47 })]
    const w = await open('real')
    expect(w.find('[data-testid="trigger-cancel-7"]').exists()).toBe(true)
    expect(w.find('[data-testid="trigger-cancel-8"]').exists()).toBe(false)
    w.unmount()
  })
  it('two waiting stops on one leg are both named, and each row reads waiting', async () => {
    list = [trig({ waiting: true }), trig({ id: 8, level: '150.00', level_text: '150.00', state: 'cancelled', waiting: true })]
    const w = await open('real')
    expect(w.get('[data-testid="stop-gone-0"]').text()).toBe('No stop on this leg now. Each is set again once you continue (or after 5 minutes) and the price is back across its level: above 100.00, above 150.00.')
    expect(w.findAll('[data-testid="trigger-state"]').map((x) => x.text())).toEqual(['waiting', 'waiting'])
    w.unmount()
  })
  it('one stop waiting while another on the leg is armed: the line names the one not watching', async () => {
    list = [trig({ waiting: true }), trig({ id: 8, level: '150.00', level_text: '150.00', state: 'armed', fired_at: null })]
    const w = await open('real')
    expect(w.get('[data-testid="stop-gone-0"]').text()).toBe('Not watching now: above 100.00. It is set again once you continue (or after 5 minutes) and the price is below 100.00.')
    w.unmount()
  })
  it('the same for one side of a waiting above and below conditional exit', async () => {
    const ce = { kind: 'conditional_exit', contract_id: null }
    list = [trig({ ...ce, waiting: true }), trig({ ...ce, id: 8, direction: 'below', level_text: '90.00', state: 'armed', fired_at: null })]
    const w = await open('real')
    expect(w.get('[data-testid="ce-gone"]').text()).toMatch(/^Not watching now: above 100\.00\. /)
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
