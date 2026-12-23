// ADR-335: with the market closed, a saved stop that is already past the last close shows the server's warning under
// the "Saved" line, on both save buttons; the next press clears it. Expected texts are written here.
import { describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'

const WARN = 'The last close is already past this level, so this exit may close the trade at the open.'
let warning = WARN
vi.mock('@/services/api', async (importActual) => {
  const actual = await importActual()
  return { ...actual, default: {
    get: (u) => (u.endsWith('/triggers') ? Promise.resolve({ data: { triggers: [] } }) : Promise.reject({ status: 404, parts: null })),
    post: () => Promise.resolve({ data: { triggers: [], last_close_warning_text: warning } }),
    delete: () => Promise.reject({ status: 404 }) } }
})
import PaperStops from '@/components/strategy/PaperStops.vue'

const legs = [{ index: 0, label: 'Sell 24500 CE', contractId: '46' }]
const open = async () => {
  const w = mount(PaperStops, { attachTo: document.body, props: { strategyId: 48, underlying: 'NIFTY', legs, kind: 'paper' } })
  await flushPromises()
  return w
}
const saveExit = async (w) => {
  await w.get('[data-testid="ce-above"]').setValue('22500')
  await w.get('[data-testid="ce-save"]').trigger('click')
  await flushPromises()
}

describe('a stop saved past the last close', () => {
  it('says so under the Saved line', async () => {
    warning = WARN
    const w = await open()
    await saveExit(w)
    expect(w.get('[data-testid="stops-saved"]').text()).toContain('Saved: exit above 22,500')
    expect(w.get('[data-testid="stops-past-close"]').text()).toBe(WARN)
    w.unmount()
  })
  it('the next save without a warning removes it', async () => {
    warning = WARN
    const w = await open()
    await saveExit(w)
    warning = null
    await saveExit(w)
    expect(w.find('[data-testid="stops-past-close"]').exists()).toBe(false)
    w.unmount()
  })
  it('typing a new level takes the line away', async () => {
    warning = WARN
    const w = await open()
    await saveExit(w)
    await w.get('[data-testid="ce-above"]').setValue('23500')
    expect(w.find('[data-testid="stops-past-close"]').exists()).toBe(false)
    w.unmount()
  })
  it('the warning is brought into view', async () => {
    warning = WARN
    const seen = []
    Element.prototype.scrollIntoView = function () { seen.push(this.dataset.testid) }
    const w = await open()
    await saveExit(w)
    await flushPromises()
    expect(seen.at(-1)).toBe('stops-past-close')
    delete Element.prototype.scrollIntoView
    w.unmount()
  })
})
