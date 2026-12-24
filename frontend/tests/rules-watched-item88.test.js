// Item 88 (ADR-350 (2), proposed; Q203): the rules checked that did not trigger are a collapsed list on the trade page,
// each in the server's words with the limit and the actual value. None quiet = no list.
import { afterEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'

let CHECK = null
const answer = (url) => {
  if (url === '/strategies/7/tracking') return Promise.resolve({ data: { strategy_id: 7, state: 'LIVE', paper_pnl: '195.00', paper_pnl_text: '+195.00', as_of: null, legs: [], detections: [] } })
  if (url === '/strategies/7/adjustment-check') return Promise.resolve({ data: CHECK })
  return Promise.reject({ status: 404, parts: null })
}
vi.mock('@/services/api', async (importActual) => {
  const actual = await importActual()
  return { ...actual, default: { get: (u) => answer(u), post: (u) => answer(u), put: (u) => answer(u) } }
})
import TrackingPanel from '@/components/strategy/TrackingPanel.vue'

const LINE = "Options' IV changed this many points since entry: 2.9000 pts (rule 3.0000 pts)"
const quiet = (over = {}) => ({ rule_id: 'T-11', trigger_id: 'T-11', needs_all: false, conditions: [LINE], ...over })
const mounted = []
async function panel(watched) {
  CHECK = { strategy_type: 'ic', results: [], watched, withheld: null, as_of_text: 'As of 11:00:00 AM IST' }
  const w = mount(TrackingPanel, { props: { savedId: 7, legs: [] } })
  mounted.push(w)
  await flushPromises()
  return w
}
const t = (w, id) => w.find(`[data-testid="${id}"]`)
afterEach(() => mounted.splice(0).forEach((w) => w.unmount()))

describe('item 88 rules being watched', () => {
  it('is collapsed by default and shows each quiet rule in words, never its id', async () => {
    const w = await panel([quiet()])
    const list = t(w, 'rules-watched')
    expect(list.element.open).toBe(false)
    expect(t(w, 'rules-watched-summary').text()).toBe('Rules being watched (1)')
    expect(t(w, 'rules-watched-item').text()).toBe(LINE)
    expect(list.text()).not.toContain('T-11')
  })

  it('says when every condition of a rule must be true', async () => {
    const w = await panel([quiet({ needs_all: true, conditions: [LINE, 'Gap at open: 0.1000 % (rule 1.0000 %)'] })])
    expect(t(w, 'rules-watched-item').text()).toContain('All of these must be true')
  })

  it('no quiet rule: no list', async () => {
    expect(t(await panel([]), 'rules-watched').exists()).toBe(false)
    expect(t(await panel(undefined), 'rules-watched').exists()).toBe(false)
  })
})
