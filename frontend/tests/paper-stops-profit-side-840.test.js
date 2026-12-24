// ADR-343 (#840): a leg stop saved on the profit side shows the server's warning under the "Saved" line, alone or with
// the ADR-335 one; the next press or a typed level clears it. Expected texts are written here.
import { describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'

const SOLD = 'This stop is on the profit side of a sold leg: it exits the leg when the price falls to 10.00. It does not limit a loss.'
const PAST = 'The last close is already past this level, so this exit may close the trade at the open.'
let reply = {}
let listed = []
vi.mock('@/services/api', async (importActual) => {
  const actual = await importActual()
  return { ...actual, default: {
    get: (u) => (u.endsWith('/triggers') ? Promise.resolve({ data: { triggers: listed } }) : Promise.reject({ status: 404, parts: null })),
    post: () => Promise.resolve({ data: { triggers: listed, ...reply } }),
    delete: () => Promise.reject({ status: 404 }) } }
})
import PaperStops from '@/components/strategy/PaperStops.vue'

const legs = [{ index: 0, label: 'Sell 24500 CE', contractId: '46' }]
const open = async () => {
  const w = mount(PaperStops, { attachTo: document.body, props: { strategyId: 48, underlying: 'NIFTY', legs, kind: 'paper' } })
  await flushPromises()
  return w
}
const saveStop = async (w) => {
  await w.get('[data-testid="stop-direction-0"]').setValue('below')
  await w.get('[data-testid="stop-level-0"]').setValue('10')
  await w.get('[data-testid="stop-save-0"]').trigger('click')
  await flushPromises()
}

describe('a leg stop saved on the profit side', () => {
  it('says so under the Saved line', async () => {
    reply = { profit_side_warning_text: SOLD }
    const w = await open()
    await saveStop(w)
    expect(w.get('[data-testid="stops-saved"]').text()).toContain('Saved: stop below 10')
    expect(w.get('[data-testid="stops-profit-side"]').text()).toBe(SOLD)
    w.unmount()
  })
  it('shows both warnings, and an already-set save warns too', async () => {
    reply = { already_set: true, profit_side_warning_text: SOLD, last_close_warning_text: PAST }
    const w = await open()
    await saveStop(w)
    expect(w.get('[data-testid="stops-saved"]').text()).toContain('Already set')
    expect(w.get('[data-testid="stops-profit-side"]').text()).toBe(SOLD)
    expect(w.get('[data-testid="stops-past-close"]').text()).toBe(PAST)
    w.unmount()
  })
  it('the next save without a warning, or a typed level, removes it', async () => {
    reply = { profit_side_warning_text: SOLD }
    const w = await open()
    await saveStop(w)
    await w.get('[data-testid="stop-level-0"]').setValue('11')
    expect(w.find('[data-testid="stops-profit-side"]').exists()).toBe(false)
    await saveStop(w)
    reply = {}
    await saveStop(w)
    expect(w.find('[data-testid="stops-profit-side"]').exists()).toBe(false)
    w.unmount()
  })
})

const armedStop = { id: 7, kind: 'leg_stop', contract_id: 46, direction: 'below', level: '10.00', level_text: '10.00', state: 'armed' }
const reread = async (w) => {
  await w.setProps({ goodReadToken: {} })
  await flushPromises()
}
const shown = (w) => ['stops-profit-side', 'stops-past-close'].filter((id) => w.find(`[data-testid="${id}"]`).exists())

describe('a warning that no longer applies', () => {
  const warn = async () => {
    reply = { profit_side_warning_text: SOLD, last_close_warning_text: PAST }
    listed = [armedStop]
    const w = await open()
    await saveStop(w)
    return w
  }
  it('goes when the direction is changed', async () => {
    const w = await warn()
    await w.get('[data-testid="stop-direction-0"]').setValue('above')
    expect(shown(w)).toEqual([])
    w.unmount()
  })
  it('stays on a reread that still has the stop armed', async () => {
    const w = await warn()
    await reread(w)
    expect(shown(w)).toEqual(['stops-profit-side', 'stops-past-close'])
    w.unmount()
  })
  it.each([
    ['is not in the list', []],
    ['is cancelled', [{ ...armedStop, state: 'cancelled' }]],
    ['is gone and another level is armed', [{ ...armedStop, id: 8, level: '12.00' }]],
  ])('goes on a reread when its stop %s', async (_name, after) => {
    const w = await warn()
    listed = after
    await reread(w)
    expect(shown(w)).toEqual([])
    w.unmount()
  })
})
