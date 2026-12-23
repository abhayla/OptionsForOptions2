// ADR-343 (#840): a leg stop saved on the profit side shows the server's warning under the "Saved" line, alone or with
// the ADR-335 one; the next press or a typed level clears it. Expected texts are written here.
import { describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'

const SOLD = 'This stop is on the profit side of a sold option: it exits the leg when the price falls to 10.00. It does not limit a loss.'
const PAST = 'The last close is already past this level, so this exit may close the trade at the open.'
let reply = {}
vi.mock('@/services/api', async (importActual) => {
  const actual = await importActual()
  return { ...actual, default: {
    get: (u) => (u.endsWith('/triggers') ? Promise.resolve({ data: { triggers: [] } }) : Promise.reject({ status: 404, parts: null })),
    post: () => Promise.resolve({ data: { triggers: [], ...reply } }),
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
